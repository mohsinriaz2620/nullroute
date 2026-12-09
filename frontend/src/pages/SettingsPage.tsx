import { useEffect, useState, type FormEvent } from "react";
import { KeyRound, Save } from "lucide-react";
import { useChangePassword, useSettings, useUpdateSettings } from "@/api/hooks";
import type { SettingsResponse } from "@/api/schema";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Toggle } from "@/components/ui/Toggle";
import { useToast } from "@/components/ui/Toast";

export function SettingsPage() {
  const { data: settings } = useSettings();
  const update = useUpdateSettings();
  const changePw = useChangePassword();
  const { notify } = useToast();

  const [form, setForm] = useState<SettingsResponse | null>(null);
  const [upstreamsText, setUpstreamsText] = useState("");
  const [curPw, setCurPw] = useState("");
  const [newPw, setNewPw] = useState("");

  useEffect(() => {
    if (settings) {
      setForm(settings);
      setUpstreamsText(settings.upstreams.join("\n"));
    }
  }, [settings]);

  const handleSave = (e: FormEvent) => {
    e.preventDefault();
    if (!form) return;
    const upstreams = upstreamsText
      .split("\n")
      .map((s) => s.trim())
      .filter(Boolean);
    update.mutate(
      { ...form, upstreams },
      {
        onSuccess: () => notify("Engine configuration persisted to SQLite"),
        onError: (err) => notify(err.message, "error"),
      },
    );
  };

  const handlePassword = (e: FormEvent) => {
    e.preventDefault();
    changePw.mutate(
      { current_password: curPw, new_password: newPw },
      {
        onSuccess: () => {
          notify("Operator Argon2id hash rotated");
          setCurPw("");
          setNewPw("");
        },
        onError: (err) => notify(err.message, "error"),
      },
    );
  };

  if (!form) {
    return (
      <p className="font-mono text-xs text-[var(--fg-muted)]">LOADING ENGINE PARAMETERS...</p>
    );
  }

  return (
    <div className="space-y-5">
      <div>
        <div className="font-mono text-[10px] font-bold uppercase tracking-widest text-cyan-500">
          PERSISTED RUNTIME PARAMETERS // SQLITE KV STORE
        </div>
        <h1 className="text-xl font-black tracking-tight">System &amp; Resolver Parameters</h1>
      </div>

      <form onSubmit={handleSave} className="grid gap-4 lg:grid-cols-2">
        <Card kicker="SYNTHESIZER // SINKHOLE" title="Blocking Response Behavior" accent="rose">
          <div className="space-y-3 font-mono text-xs">
            <div>
              <label className="mb-1 block text-[10px] uppercase text-[var(--fg-muted)]">
                Sinkhole Synthesis Mode
              </label>
              <select
                value={form.blocking_mode}
                onChange={(e) =>
                  setForm({
                    ...form,
                    blocking_mode: e.target.value as SettingsResponse["blocking_mode"],
                  })
                }
                className="w-full rounded-md border bg-[var(--bg)] px-3 py-2"
              >
                <option value="null">NULL ROUTE (0.0.0.0 / :: / HTTPS NODATA)</option>
                <option value="nxdomain">NXDOMAIN (RCODE 3)</option>
                <option value="refused">REFUSED (RCODE 5)</option>
                <option value="nodata">NODATA (Empty NOERROR)</option>
                <option value="custom">CUSTOM SINKHOLE IP</option>
              </select>
            </div>

            <div>
              <label className="mb-1 block text-[10px] uppercase text-[var(--fg-muted)]">
                Synthetic Reply TTL (Seconds)
              </label>
              <input
                type="number"
                min={0}
                max={86400}
                value={form.blocked_ttl}
                onChange={(e) => setForm({ ...form, blocked_ttl: Number(e.target.value) })}
                className="w-full rounded-md border bg-[var(--bg)] px-3 py-2"
              />
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-1 block text-[10px] uppercase text-[var(--fg-muted)]">
                  Custom IPv4
                </label>
                <input
                  type="text"
                  value={form.custom_ipv4}
                  onChange={(e) => setForm({ ...form, custom_ipv4: e.target.value })}
                  className="w-full rounded-md border bg-[var(--bg)] px-3 py-2"
                />
              </div>
              <div>
                <label className="mb-1 block text-[10px] uppercase text-[var(--fg-muted)]">
                  Custom IPv6
                </label>
                <input
                  type="text"
                  value={form.custom_ipv6}
                  onChange={(e) => setForm({ ...form, custom_ipv6: e.target.value })}
                  className="w-full rounded-md border bg-[var(--bg)] px-3 py-2"
                />
              </div>
            </div>
          </div>
        </Card>

        <Card
          kicker="CACHE & PRIVACY // TELEMETRY"
          title="Optimistic Cache & IP Masking"
          accent="cyan"
        >
          <div className="space-y-3 font-mono text-xs">
            <div>
              <label className="mb-1 block text-[10px] uppercase text-[var(--fg-muted)]">
                Client IP Privacy Masking
              </label>
              <select
                value={form.privacy}
                onChange={(e) =>
                  setForm({
                    ...form,
                    privacy: e.target.value as SettingsResponse["privacy"],
                  })
                }
                className="w-full rounded-md border bg-[var(--bg)] px-3 py-2"
              >
                <option value="full">FULL (Unmasked Client IPs)</option>
                <option value="anonymized">ANONYMIZED (/24 IPv4, /48 IPv6)</option>
                <option value="counters">COUNTERS-ONLY (Zero Log Persistence)</option>
              </select>
            </div>

            <div className="flex items-center justify-between rounded-md border bg-[var(--surface-elevated)] p-3">
              <div>
                <div className="font-bold">Optimistic Stale-While-Revalidate</div>
                <div className="mt-0.5 text-[11px] text-[var(--fg-muted)]">
                  Serve expired cache hits ({form.optimistic_ttl}s TTL) with single-flight refresh.
                </div>
              </div>
              <Toggle
                checked={form.optimistic_cache}
                label="Optimistic cache"
                onChange={(checked) => setForm({ ...form, optimistic_cache: checked })}
              />
            </div>
          </div>
        </Card>

        <Card
          kicker="EGRESS // ENCRYPTED RESOLVERS"
          title="Upstream Forwarder Topology"
          accent="emerald"
          className="lg:col-span-2"
        >
          <div className="grid gap-4 font-mono text-xs md:grid-cols-3">
            <div>
              <label className="mb-1 block text-[10px] uppercase text-[var(--fg-muted)]">
                Dispatch Strategy
              </label>
              <select
                value={form.upstream_strategy}
                onChange={(e) =>
                  setForm({
                    ...form,
                    upstream_strategy: e.target.value as SettingsResponse["upstream_strategy"],
                  })
                }
                className="w-full rounded-md border bg-[var(--bg)] px-3 py-2"
              >
                <option value="failover">FAILOVER (EWMA Health Ordered)</option>
                <option value="race">PARALLEL RACE (Lowest RTT Wins)</option>
              </select>
              <div className="mt-4">
                <Button type="submit" className="w-full" disabled={update.isPending}>
                  <Save className="h-3.5 w-3.5" /> APPLY ENGINE CONFIG
                </Button>
              </div>
            </div>

            <div className="md:col-span-2">
              <label className="mb-1 block text-[10px] uppercase text-[var(--fg-muted)]">
                Upstream Resolver URIs (tls://, https://, udp://, tcp:// — one per line)
              </label>
              <textarea
                rows={4}
                value={upstreamsText}
                onChange={(e) => setUpstreamsText(e.target.value)}
                className="w-full rounded-md border bg-[var(--bg)] p-3 font-mono text-xs"
              />
            </div>
          </div>
        </Card>
      </form>

      <Card kicker="SECURITY // CREDENTIALS" title="Rotate Operator Passphrase" accent="amber">
        <form onSubmit={handlePassword} className="grid gap-3 font-mono text-xs sm:grid-cols-3">
          <input
            type="password"
            required
            placeholder="Current passphrase"
            value={curPw}
            onChange={(e) => setCurPw(e.target.value)}
            className="rounded-md border bg-[var(--bg)] px-3 py-2"
          />
          <input
            type="password"
            required
            minLength={8}
            placeholder="New passphrase (>= 8 chars)"
            value={newPw}
            onChange={(e) => setNewPw(e.target.value)}
            className="rounded-md border bg-[var(--bg)] px-3 py-2"
          />
          <Button type="submit" variant="secondary" disabled={changePw.isPending}>
            <KeyRound className="h-3.5 w-3.5" /> ROTATE ARGON2ID HASH
          </Button>
        </form>
      </Card>
    </div>
  );
}
