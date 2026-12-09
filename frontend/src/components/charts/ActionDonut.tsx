import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import { formatNumber } from "@/lib/format";

interface ActionDonutProps {
  allowed: number;
  blocked: number;
  cached: number;
}

const SLICES_META = [
  { key: "Allowed", color: "#10b981", dot: "bg-emerald-400" },
  { key: "Sinkholed", color: "#f43f5e", dot: "bg-rose-500" },
  { key: "Cached", color: "#06b6d4", dot: "bg-cyan-400" },
];

export function ActionDonut({ allowed, blocked, cached }: ActionDonutProps) {
  const total = allowed + blocked + cached;
  if (total === 0) {
    return (
      <div className="flex h-64 items-center justify-center rounded-md border border-dashed bg-[var(--surface-elevated)] font-mono text-xs text-[var(--fg-muted)]">
        AWAITING RESOLUTION TRAFFIC...
      </div>
    );
  }

  const values = [allowed, blocked, cached];
  const slices = SLICES_META.map((m, i) => ({
    name: m.key,
    value: values[i],
    color: m.color,
    dot: m.dot,
    pct: ((values[i] / total) * 100).toFixed(1),
  }));

  return (
    <div className="flex h-64 flex-col justify-between gap-3">
      <div className="relative h-40 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={slices}
              dataKey="value"
              nameKey="name"
              innerRadius={48}
              outerRadius={68}
              paddingAngle={3}
              stroke="none"
            >
              {slices.map((s) => (
                <Cell key={s.name} fill={s.color} />
              ))}
            </Pie>
            <Tooltip
              contentStyle={{
                backgroundColor: "#0c121e",
                borderColor: "#1d293d",
                borderRadius: "6px",
                fontFamily: "monospace",
                fontSize: "11px",
                color: "#f1f5f9",
              }}
            />
          </PieChart>
        </ResponsiveContainer>
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
          <span className="font-mono text-[10px] uppercase text-[var(--fg-muted)]">TOTAL</span>
          <span className="font-mono text-base font-black tabular-nums">
            {formatNumber(total)}
          </span>
        </div>
      </div>

      <div className="grid grid-cols-3 gap-2 border-t pt-2.5 font-mono text-[11px]">
        {slices.map((s) => (
          <div key={s.name} className="rounded border bg-[var(--surface-elevated)] px-2 py-1.5">
            <div className="flex items-center gap-1.5 text-[10px] text-[var(--fg-muted)]">
              <span className={`h-2 w-2 rounded-full ${s.dot}`} />
              {s.name}
            </div>
            <div className="mt-0.5 font-bold tabular-nums">{s.pct}%</div>
          </div>
        ))}
      </div>
    </div>
  );
}
