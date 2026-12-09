import { useState, type FormEvent } from "react";
import { ArrowRight, Radar } from "lucide-react";
import { useDiagnosticsQuery } from "@/api/hooks";
import { HeaderInspector } from "@/components/HeaderInspector";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Toggle } from "@/components/ui/Toggle";
import { formatMs } from "@/lib/format";

const TYPES = ["A", "AAAA", "CNAME", "MX", "TXT", "NS", "PTR", "SOA", "HTTPS"];

export function DiagnosticsPage() {
  const [name, setName] = useState("example.com");
  const [qtype, setQtype] = useState("A");
  const [skipCache, setSkipCache] = useState(false);
  const diag = useDiagnosticsQuery();

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    diag.mutate({ name: name.trim(), type: qtype, skip_cache: skipCache });
  };

  const timingsEntries = diag.data ? Object.entries(diag.data.stage_timings_ms) : [];
  const maxStageMs = Math.max(0.01, ...timingsEntries.map(([, v]) => v));

  return (
    <div className="space-y-4">
      <div>
        <div className="font-mono text-[10px] font-bold uppercase tracking-widest text-cyan-500">
          HAND-WRITTEN RFC 1035 PARSER // PACKET &amp; PIPELINE DISSECTOR
        </div>
        <h1 className="text-xl font-black tracking-tight">Wire Protocol Lab</h1>
      </div>

      <Card accent="cyan">
        <form onSubmit={handleSubmit} className="space-y-3 font-mono text-xs">
          <div className="flex flex-wrap items-center gap-2.5">
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Enter FQDN to dissect..."
              className="min-w-[220px] flex-1 rounded-md border bg-[var(--bg)] px-3 py-2 text-sm font-semibold"
            />

            <div className="flex flex-wrap gap-1">
              {TYPES.map((t) => (
                <button
                  key={t}
                  type="button"
                  onClick={() => setQtype(t)}
                  className={`rounded border px-2 py-1.5 text-[11px] font-bold transition-colors ${
                    qtype === t
                      ? "border-cyan-400 bg-cyan-500/20 text-cyan-600 dark:text-cyan-300"
                      : "bg-[var(--surface-elevated)] text-[var(--fg-muted)] hover:text-[var(--fg)]"
                  }`}
                >
                  {t}
                </button>
              ))}
            </div>

            <div className="flex items-center gap-2 rounded-md border bg-[var(--surface-elevated)] px-2.5 py-1.5">
              <Toggle
                checked={skipCache}
                label="Bypass LRU cache"
                onChange={(checked) => setSkipCache(checked)}
              />
              <span className="text-[11px]">BYPASS CACHE</span>
            </div>

            <Button type="submit" disabled={diag.isPending}>
              <Radar className="h-3.5 w-3.5" />
              {diag.isPending ? "DISSECTING..." : "DISSECT"}
            </Button>
          </div>
        </form>
      </Card>

      {diag.data && (
        <div className="grid gap-4 lg:grid-cols-12">
          {/* Left Column: Pipeline Waterfall + Answer RRs */}
          <div className="space-y-4 lg:col-span-5">
            <Card kicker="EXECUTION // WATERFALL" title="Pipeline Stage Timings">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2 rounded border bg-[var(--surface-elevated)] p-2.5 font-mono text-xs">
                <div className="flex items-center gap-2">
                  <Badge action={diag.data.action} />
                  <span className="font-bold">{diag.data.rcode}</span>
                </div>
                <span className="font-black text-cyan-500 tabular-nums">
                  TOTAL {formatMs(diag.data.total_ms)}
                </span>
              </div>

              <div className="space-y-2 font-mono text-xs">
                {timingsEntries.map(([stage, ms]) => {
                  const pct = Math.max(4, Math.round((ms / maxStageMs) * 100));
                  return (
                    <div key={stage} className="space-y-1">
                      <div className="flex justify-between text-[11px]">
                        <span className="uppercase text-[var(--fg-muted)]">{stage}</span>
                        <span className="font-bold tabular-nums">{formatMs(ms)}</span>
                      </div>
                      <div className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--surface-muted)]">
                        <div
                          className="h-full rounded-full bg-cyan-400"
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>

              {diag.data.matched_rule && (
                <div className="mt-3 rounded border border-rose-500/35 bg-rose-500/10 px-2.5 py-1.5 font-mono text-[11px] text-rose-400">
                  MATCHED RULE: {diag.data.matched_rule}
                </div>
              )}

              {(diag.data.cname_chain ?? []).length > 0 && (
                <div className="mt-3 rounded border bg-[var(--surface-elevated)] p-2.5 font-mono text-[11px]">
                  <div className="mb-1 text-[10px] text-[var(--fg-muted)]">CNAME UNCLOAK PATH</div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="font-bold">{diag.data.qname}</span>
                    {(diag.data.cname_chain ?? []).map((hop, i) => (
                      <span key={i} className="inline-flex items-center gap-1 text-amber-400">
                        <ArrowRight className="h-3 w-3" /> {hop}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </Card>

            <Card kicker="SECTION // ANSWERS" title="Decoded Answer Resource Records">
              {(diag.data.answers ?? []).length === 0 ? (
                <p className="font-mono text-xs text-[var(--fg-muted)]">
                  0 RRs in Answer section (NODATA / NXDOMAIN).
                </p>
              ) : (
                <div className="divide-y rounded border bg-[var(--surface-elevated)] font-mono text-xs">
                  {(diag.data.answers ?? []).map((ans, idx) => (
                    <div key={idx} className="flex items-center justify-between gap-2 px-3 py-2">
                      <span className="truncate text-[var(--fg-muted)]">{ans.name}</span>
                      <span className="shrink-0">
                        <strong className="text-cyan-400">{ans.rtype}</strong> • {ans.ttl}s •{" "}
                        <strong>{ans.data}</strong>
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </div>

          {/* Right Column: 16-Bit Header Register Map + Wire Hex Dump */}
          <div className="space-y-4 lg:col-span-7">
            {diag.data.header && (
              <Card kicker="WIRE // HEADER" title="12-Byte DNS Header Bit-Field Map">
                <HeaderInspector header={diag.data.header} />
              </Card>
            )}

            {diag.data.hex_dump && (
              <Card kicker="WIRE // OCTETS" title="Raw DNS Reply Payload (Hex + ASCII)">
                <pre className="overflow-x-auto rounded-md border border-slate-800 bg-slate-950 p-4 font-mono text-xs leading-relaxed text-cyan-300">
                  {diag.data.hex_dump}
                </pre>
              </Card>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
