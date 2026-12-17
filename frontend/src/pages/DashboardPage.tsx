import { useState } from "react";
import { Activity, Ban, Cpu, Zap } from "lucide-react";
import { useSummary, useTimeseries, useTopList } from "@/api/hooks";
import { ActionDonut } from "@/components/charts/ActionDonut";
import { QueriesChart } from "@/components/charts/QueriesChart";
import { LiveFeed } from "@/components/LiveFeed";
import { Card } from "@/components/ui/Card";
import { formatMs, formatNumber } from "@/lib/format";

export function DashboardPage() {
  const [range, setRange] = useState<"1h" | "6h" | "24h">("24h");
  const { data: summary } = useSummary();
  const { data: series = [] } = useTimeseries(range);
  const { data: topBlocked = [] } = useTopList("blocked", 7);
  const { data: topClients = [] } = useTopList("clients", 7);

  const maxBlockedCount = topBlocked[0]?.count ?? 1;
  const maxClientCount = topClients[0]?.count ?? 1;

  const kpis = [
    {
      kicker: "INGRESS // TOTAL",
      label: "Processed Frames",
      value: formatNumber(summary?.total_queries ?? 0),
      sub: `${formatNumber(summary?.allowed_queries ?? 0)} forwarded upstream`,
      accent: "cyan" as const,
      icon: Activity,
    },
    {
      kicker: "SINKHOLE // RATIO",
      label: "Null-Routed Traffic",
      value: `${(summary?.blocked_pct ?? 0).toFixed(1)}%`,
      sub: `${formatNumber(summary?.blocked_queries ?? 0)} queries neutralized`,
      accent: "rose" as const,
      icon: Ban,
    },
    {
      kicker: "CACHE // EFFICIENCY",
      label: "LRU Hit Ratio",
      value: `${(summary?.cache_hit_pct ?? 0).toFixed(1)}%`,
      sub: `${formatNumber(summary?.cached_queries ?? 0)} zero-RTT answers`,
      accent: "emerald" as const,
      icon: Zap,
    },
    {
      kicker: "PIPELINE // LATENCY",
      label: "Mean Resolution Time",
      value: formatMs(summary?.avg_latency_ms ?? 0),
      sub: `${formatNumber(summary?.blocklist_size ?? 0)} compiled rules`,
      accent: "violet" as const,
      icon: Cpu,
    },
  ];

  return (
    <div className="space-y-5">
      {/* KPI Bento Strip */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {kpis.map((k) => {
          const Icon = k.icon;
          return (
            <Card key={k.label} accent={k.accent}>
              <div className="flex items-start justify-between">
                <div>
                  <div className="font-mono text-[10px] font-bold uppercase tracking-widest text-[var(--fg-muted)]">
                    {k.kicker}
                  </div>
                  <div className="mt-1.5 font-mono text-2xl font-black tracking-tight tabular-nums">
                    {k.value}
                  </div>
                  <div className="mt-1 text-xs font-medium text-[var(--fg)]">{k.label}</div>
                  <div className="mt-0.5 font-mono text-[11px] text-[var(--fg-muted)]">{k.sub}</div>
                </div>
                <div className="rounded-md border bg-[var(--surface-elevated)] p-2 text-cyan-500">
                  <Icon className="h-4 w-4" />
                </div>
              </div>
            </Card>
          );
        })}
      </div>

      {/* Primary Telemetry Row: Stacked Histogram + Verdict Radial Gauge */}
      <div className="grid gap-4 lg:grid-cols-12">
        <Card
          kicker="TEMPORAL // TELEMETRY"
          title="DNS Resolution Volume & Sinkhole Activity"
          className="lg:col-span-8"
          action={
            <div className="inline-flex rounded-md border bg-[var(--surface-elevated)] p-0.5 font-mono text-[11px]">
              {(["1h", "6h", "24h"] as const).map((w) => (
                <button
                  key={w}
                  type="button"
                  onClick={() => setRange(w)}
                  className={`rounded px-2.5 py-0.5 font-bold uppercase transition-colors ${
                    range === w
                      ? "bg-cyan-500 text-slate-950"
                      : "text-[var(--fg-muted)] hover:text-[var(--fg)]"
                  }`}
                >
                  {w}
                </button>
              ))}
            </div>
          }
        >
          <QueriesChart data={series} />
        </Card>

        <Card
          kicker="DISTRIBUTION // VERDICTS"
          title="Pipeline Outcome Split"
          className="lg:col-span-4"
        >
          <ActionDonut
            allowed={summary?.allowed_queries ?? 0}
            blocked={summary?.blocked_queries ?? 0}
            cached={summary?.cached_queries ?? 0}
          />
        </Card>
      </div>

      {/* Bottom Row: Live Wire Stream + Ranked Threat/Endpoint Matrices */}
      <div className="grid gap-4 lg:grid-cols-12">
        <Card
          kicker="REALTIME // WIRE STREAM"
          title="Live Ingress Packet Feed"
          className="lg:col-span-6"
        >
          <LiveFeed />
        </Card>

        <Card
          kicker="THREAT // LEADERBOARD"
          title="Top Null-Routed Domains"
          className="lg:col-span-3"
        >
          {topBlocked.length === 0 ? (
            <p className="py-6 text-center font-mono text-xs text-[var(--fg-muted)]">
              0 sinkholed domains recorded.
            </p>
          ) : (
            <ul className="space-y-2.5 font-mono text-xs">
              {topBlocked.map((item) => {
                const widthPct = Math.max(8, Math.round((item.count / maxBlockedCount) * 100));
                return (
                  <li key={item.name} className="space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate">{item.name}</span>
                      <span className="font-bold text-rose-500 tabular-nums">
                        {formatNumber(item.count)}
                      </span>
                    </div>
                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--surface-muted)]">
                      <div
                        className="h-full rounded-full bg-rose-500"
                        style={{ width: `${widthPct}%` }}
                      />
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </Card>

        <Card
          kicker="ENDPOINTS // SOURCES"
          title="Most Active Client IPs"
          className="lg:col-span-3"
        >
          {topClients.length === 0 ? (
            <p className="py-6 text-center font-mono text-xs text-[var(--fg-muted)]">
              0 client endpoints observed.
            </p>
          ) : (
            <ul className="space-y-2.5 font-mono text-xs">
              {topClients.map((item) => {
                const widthPct = Math.max(8, Math.round((item.count / maxClientCount) * 100));
                return (
                  <li key={item.name} className="space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate">{item.label ?? item.name}</span>
                      <span className="font-bold text-cyan-500 tabular-nums">
                        {formatNumber(item.count)}
                      </span>
                    </div>
                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--surface-muted)]">
                      <div
                        className="h-full rounded-full bg-cyan-500"
                        style={{ width: `${widthPct}%` }}
                      />
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </Card>
      </div>
    </div>
  );
}
