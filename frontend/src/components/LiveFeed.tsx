import { useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { useEventStream } from "@/hooks/useEventStream";
import { formatMs, formatQType, formatTime } from "@/lib/format";

export function LiveFeed() {
  const [paused, setPaused] = useState(false);
  const { events, connected } = useEventStream(!paused);

  return (
    <div className="space-y-2.5">
      <div className="flex items-center justify-between font-mono text-[11px]">
        <div className="inline-flex items-center gap-2">
          <span
            className={`h-2 w-2 rounded-full ${
              paused
                ? "bg-amber-400"
                : connected
                  ? "animate-pulse bg-cyan-400"
                  : "bg-rose-500"
            }`}
          />
          <span className="uppercase tracking-wider text-[var(--fg-muted)]">
            {paused ? "STREAM FROZEN" : connected ? "SSE UPLINK ACTIVE" : "RECONNECTING..."}
          </span>
        </div>
        <button
          type="button"
          onClick={() => setPaused((p) => !p)}
          className="rounded border bg-[var(--surface-elevated)] px-2 py-0.5 text-[10px] font-bold hover:border-cyan-400"
        >
          {paused ? "RESUME STREAM" : "FREEZE"}
        </button>
      </div>

      <div className="max-h-80 overflow-y-auto divide-y rounded-md border bg-[var(--surface-elevated)] font-mono text-xs">
        {events.length === 0 ? (
          <div className="p-6 text-center text-[11px] text-[var(--fg-muted)]">
            LISTENING ON UDP/TCP/DoT/DoH FOR DNS FRAMES...
          </div>
        ) : (
          events.map((ev, idx) => (
            <div
              key={`${ev.ts}-${idx}`}
              className="flex items-center justify-between gap-3 px-3 py-2 hover:bg-[var(--surface-muted)]/60"
            >
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <span className="rounded bg-[var(--surface-muted)] px-1.5 py-0.5 text-[10px] font-bold text-cyan-600 dark:text-cyan-300">
                    {formatQType(ev.qtype)}
                  </span>
                  <span className="truncate font-semibold text-[var(--fg)]">{ev.qname}</span>
                </div>
                <div className="mt-0.5 text-[10px] text-[var(--fg-muted)]">
                  {formatTime(ev.ts)} :: {ev.client_name ? `${ev.client_name} (${ev.client_ip})` : ev.client_ip} [{ev.transport.toUpperCase()}]
                </div>
              </div>
              <div className="flex shrink-0 items-center gap-2.5">
                <span className="text-[10px] text-[var(--fg-muted)] tabular-nums">
                  {formatMs(ev.latency_ms)}
                </span>
                <Badge action={ev.action} />
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
