import type { StatsSummaryResponse } from "@/api/schema";
import { formatMs, formatNumber } from "@/lib/format";

interface TelemetryRibbonProps {
  summary?: StatsSummaryResponse;
}

export function Sidebar({ summary }: TelemetryRibbonProps) {
  return (
    <div
      role="region"
      aria-label="Live engine telemetry ribbon"
      className="border-b bg-[var(--surface-elevated)]/90 font-mono text-[11px]"
    >
      <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-1.5 md:px-6">
        <div className="flex flex-wrap items-center gap-4">
          <span className="inline-flex items-center gap-1.5 text-[var(--fg-muted)]">
            <span className="h-1.5 w-1.5 rounded-full bg-cyan-400" />
            RULESET:{" "}
            <strong className="text-[var(--fg)] tabular-nums">
              {formatNumber(summary?.blocklist_size ?? 0)}
            </strong>
          </span>
          <span className="text-[var(--fg-muted)]">
            SINKHOLED:{" "}
            <strong className="text-rose-500 tabular-nums">
              {(summary?.blocked_pct ?? 0).toFixed(1)}%
            </strong>
          </span>
          <span className="text-[var(--fg-muted)]">
            CACHE HIT:{" "}
            <strong className="text-cyan-500 tabular-nums">
              {(summary?.cache_hit_pct ?? 0).toFixed(1)}%
            </strong>
          </span>
          <span className="text-[var(--fg-muted)]">
            AVG RTT:{" "}
            <strong className="text-emerald-500 tabular-nums">
              {formatMs(summary?.avg_latency_ms ?? 0)}
            </strong>
          </span>
        </div>

        <div className="hidden items-center gap-1.5 text-[10px] text-[var(--fg-muted)] md:flex">
          <span className="rounded border px-1.5 py-0.5">UDP/53</span>
          <span className="rounded border px-1.5 py-0.5">TCP/53</span>
          <span className="rounded border px-1.5 py-0.5">DoT/853</span>
          <span className="rounded border px-1.5 py-0.5">DoH/443</span>
        </div>
      </div>
    </div>
  );
}
