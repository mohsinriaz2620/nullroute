import { useState, type FormEvent } from "react";
import { Network, Pause, Play, Plus, Trash2 } from "lucide-react";
import {
  useClients,
  useCreateClient,
  useDeleteClient,
  useUpdateClient,
} from "@/api/hooks";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Modal } from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";

export function ClientsPage() {
  const { data: clients = [] } = useClients();
  const createClient = useCreateClient();
  const updateClient = useUpdateClient();
  const deleteClient = useDeleteClient();
  const { notify } = useToast();

  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [network, setNetwork] = useState("");
  const [blockingMode, setBlockingMode] = useState("");

  const handleAdd = (e: FormEvent) => {
    e.preventDefault();
    createClient.mutate(
      {
        name,
        network,
        blocking_mode: blockingMode || null,
      },
      {
        onSuccess: () => {
          notify("CIDR subnet policy deployed");
          setName("");
          setNetwork("");
          setBlockingMode("");
          setOpen(false);
        },
        onError: (err) => notify(err.message, "error"),
      },
    );
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="font-mono text-[10px] font-bold uppercase tracking-widest text-cyan-500">
            LONGEST-PREFIX CIDR MATCHER // PER-SUBNET ENFORCEMENT
          </div>
          <h1 className="text-xl font-black tracking-tight">Subnet &amp; Endpoint Policies</h1>
        </div>
        <Button onClick={() => setOpen(true)}>
          <Plus className="h-3.5 w-3.5" /> NEW CIDR POLICY
        </Button>
      </div>

      {clients.length === 0 ? (
        <Card accent="cyan">
          <p className="py-10 text-center font-mono text-xs text-[var(--fg-muted)]">
            0 custom CIDR policies active. All endpoints inherit global sinkhole configuration.
          </p>
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {clients.map((c) => {
            const isPaused = Boolean(c.paused_until && c.paused_until * 1000 > Date.now());
            return (
              <Card key={c.id} accent={isPaused ? "amber" : "emerald"}>
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <div className="rounded border bg-[var(--surface-elevated)] p-2 text-cyan-500">
                      <Network className="h-4 w-4" />
                    </div>
                    <div>
                      <div className="font-bold">{c.name}</div>
                      <div className="font-mono text-xs font-semibold text-cyan-600 dark:text-cyan-300">
                        {c.network}
                      </div>
                    </div>
                  </div>
                  <span
                    className={`rounded border px-2 py-0.5 font-mono text-[10px] font-bold ${
                      isPaused
                        ? "border-amber-500/40 bg-amber-500/10 text-amber-400"
                        : "border-emerald-500/40 bg-emerald-500/10 text-emerald-400"
                    }`}
                  >
                    {isPaused ? "BYPASSED" : "ARMED"}
                  </span>
                </div>

                <div className="mt-4 flex items-center justify-between border-t pt-3 font-mono text-xs">
                  <span className="text-[11px] text-[var(--fg-muted)]">
                    MODE:{" "}
                    <strong className="uppercase text-[var(--fg)]">
                      {c.blocking_mode ?? "GLOBAL"}
                    </strong>
                  </span>

                  <div className="flex items-center gap-1.5">
                    {isPaused ? (
                      <Button
                        size="sm"
                        onClick={() => updateClient.mutate({ id: c.id, clear_pause: true })}
                      >
                        <Play className="h-3 w-3" /> ARM
                      </Button>
                    ) : (
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => updateClient.mutate({ id: c.id, pause_minutes: 15 })}
                      >
                        <Pause className="h-3 w-3" /> 15M
                      </Button>
                    )}
                    <Button
                      size="sm"
                      variant="ghost"
                      aria-label={`Delete ${c.name}`}
                      onClick={() =>
                        deleteClient.mutate(c.id, { onSuccess: () => notify("Policy removed") })
                      }
                    >
                      <Trash2 className="h-3.5 w-3.5 text-rose-500" />
                    </Button>
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      )}

      <Modal open={open} title="Define CIDR Subnet / Endpoint Policy" onClose={() => setOpen(false)}>
        <form onSubmit={handleAdd} className="space-y-4 font-mono text-xs">
          <div>
            <label className="mb-1 block text-[10px] uppercase text-[var(--fg-muted)]">
              Segment Name
            </label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="IoT VLAN / Lab Subnet"
              className="w-full rounded-md border bg-[var(--bg)] px-3 py-2"
            />
          </div>
          <div>
            <label className="mb-1 block text-[10px] uppercase text-[var(--fg-muted)]">
              IPv4 / IPv6 CIDR Prefix
            </label>
            <input
              type="text"
              required
              value={network}
              onChange={(e) => setNetwork(e.target.value)}
              placeholder="10.0.50.0/24 or 192.168.1.15/32"
              className="w-full rounded-md border bg-[var(--bg)] px-3 py-2"
            />
          </div>
          <div>
            <label className="mb-1 block text-[10px] uppercase text-[var(--fg-muted)]">
              Sinkhole Synthesis Override
            </label>
            <select
              value={blockingMode}
              onChange={(e) => setBlockingMode(e.target.value)}
              className="w-full rounded-md border bg-[var(--bg)] px-3 py-2"
            >
              <option value="">Inherit Global Policy</option>
              <option value="null">NULL (0.0.0.0 / ::)</option>
              <option value="nxdomain">NXDOMAIN</option>
              <option value="refused">REFUSED</option>
              <option value="nodata">NODATA</option>
              <option value="custom">CUSTOM SINK IP</option>
            </select>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setOpen(false)}>
              CANCEL
            </Button>
            <Button type="submit">DEPLOY POLICY</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
