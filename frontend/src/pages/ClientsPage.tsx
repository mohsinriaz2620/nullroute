import { useState } from "react";
import { Pause, Pencil, Play, Plus, Power, Trash2 } from "lucide-react";
import { useClients, useDeleteClient, useDevices, useUpdateClient } from "@/api/hooks";
import type { ClientProfileItem, DevicePolicy } from "@/api/schema";
import { DeviceEditor, type DeviceDraft } from "@/components/DeviceEditor";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { useToast } from "@/components/ui/Toast";
import { formatDateTime, formatNumber } from "@/lib/format";

const EMPTY: DevicePolicy = {
  block_domains: [],
  allow_domains: [],
  categories: [],
  allow_only: false,
  block_all: false,
  schedule: null,
};

function describe(c: ClientProfileItem): string {
  const p = c.policy ?? EMPTY;
  const parts: string[] = [];
  if (p.allow_only) parts.push(`Exam mode: only ${p.allow_domains?.length ?? 0} allowed sites`);
  if (p.categories?.length) parts.push(`Blocks ${p.categories.join(", ")}`);
  if (p.block_domains?.length) parts.push(`${p.block_domains.length} blocked sites`);
  if (p.schedule) {
    const what = p.schedule.action === "block_all" ? "Internet off" : "Rules active";
    parts.push(`${what} ${p.schedule.start} to ${p.schedule.end}`);
  }
  return parts.join(". ") || "Uses the rules for everyone";
}

export function ClientsPage() {
  const { data: clients = [] } = useClients();
  const { data: devices = [] } = useDevices();
  const updateClient = useUpdateClient();
  const deleteClient = useDeleteClient();
  const { notify } = useToast();
  const [draft, setDraft] = useState<DeviceDraft | null>(null);

  const onError = (err: Error) => notify(err.message, "error");
  const configured = new Set(clients.map((c) => c.network.replace(/\/(32|128)$/, "")));
  const create = (network = "") =>
    setDraft({ name: "", network, blocking_mode: null, extra_lists: [], policy: EMPTY });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-black tracking-tight">Devices</h1>
          <p className="text-sm text-[var(--fg-muted)]">
            Name a device and give it its own rules. Use a range like 192.168.1.0/24 for a whole lab.
          </p>
        </div>
        <Button onClick={() => create()}>
          <Plus className="h-3.5 w-3.5" /> Add device or range
        </Button>
      </div>

      {clients.length > 0 && (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {clients.map((c) => {
            const paused = Boolean(c.paused_until && c.paused_until * 1000 > Date.now());
            const policy = c.policy ?? EMPTY;
            const state = paused ? "Paused" : c.internet_off ? "Internet off" : "Active";
            return (
              <Card key={c.id} accent={paused ? "amber" : c.internet_off ? "rose" : "emerald"}>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-bold">{c.name}</div>
                    <div className="font-mono text-xs">{c.network}</div>
                  </div>
                  <span className="rounded border px-2 py-0.5 text-xs font-bold">{state}</span>
                </div>
                <p className="mt-2 min-h-8 text-xs text-[var(--fg-muted)]">{describe(c)}</p>
                <div className="mt-3 flex flex-wrap gap-1.5 border-t pt-3">
                  <Button
                    size="sm"
                    variant={policy.block_all ? "primary" : "danger"}
                    onClick={() =>
                      updateClient.mutate(
                        { id: c.id, policy: { ...policy, block_all: !policy.block_all } },
                        { onError },
                      )
                    }
                  >
                    <Power className="h-3 w-3" />
                    {policy.block_all ? "Turn internet on" : "Turn internet off"}
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() =>
                      updateClient.mutate(
                        paused ? { id: c.id, clear_pause: true } : { id: c.id, pause_minutes: 15 },
                        { onError },
                      )
                    }
                  >
                    {paused ? <Play className="h-3 w-3" /> : <Pause className="h-3 w-3" />}
                    {paused ? "Resume" : "Pause 15 min"}
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    aria-label={`Edit ${c.name}`}
                    onClick={() => setDraft({ ...c, policy })}
                  >
                    <Pencil className="h-3.5 w-3.5" />
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    aria-label={`Delete ${c.name}`}
                    onClick={() =>
                      deleteClient.mutate(c.id, {
                        onSuccess: () => notify(`${c.name} removed`),
                        onError,
                      })
                    }
                  >
                    <Trash2 className="h-3.5 w-3.5 text-rose-500" />
                  </Button>
                </div>
              </Card>
            );
          })}
        </div>
      )}

      <Card title="Seen on the network">
        {devices.length === 0 ? (
          <p className="py-8 text-center text-sm text-[var(--fg-muted)]">
            No devices yet. They appear a few seconds after their first DNS lookup.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-[var(--fg-muted)]">
                <tr>
                  {["Device", "IP address", "Lookups", "Blocked", "Last seen", ""].map((h) => (
                    <th key={h} className="px-2 py-2 font-semibold">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y">
                {devices.map((d) => (
                  <tr key={d.ip}>
                    <td className="px-2 py-2 font-bold">{d.name ?? "Unnamed"}</td>
                    <td className="px-2 py-2 font-mono">{d.ip}</td>
                    <td className="px-2 py-2 tabular-nums">{formatNumber(d.queries)}</td>
                    <td className="px-2 py-2 tabular-nums">{formatNumber(d.blocked)}</td>
                    <td className="px-2 py-2">{formatDateTime(d.last_seen)}</td>
                    <td className="px-2 py-2 text-right">
                      {!configured.has(d.ip) && (
                        <Button size="sm" variant="secondary" onClick={() => create(d.ip)}>
                          Name and set rules
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {draft && <DeviceEditor draft={draft} onClose={() => setDraft(null)} />}
    </div>
  );
}
