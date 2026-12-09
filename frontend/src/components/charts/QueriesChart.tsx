import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { TimeseriesPoint } from "@/api/schema";
import { formatTime } from "@/lib/format";

interface QueriesChartProps {
  data: TimeseriesPoint[];
}

export function QueriesChart({ data }: QueriesChartProps) {
  if (data.length === 0) {
    return (
      <div className="flex h-64 flex-col items-center justify-center rounded-md border border-dashed bg-[var(--surface-elevated)] font-mono text-xs text-[var(--fg-muted)]">
        <span>NO TELEMETRY BUCKETS RECORDED IN ACTIVE WINDOW</span>
      </div>
    );
  }

  const formatted = data.map((d) => ({
    ...d,
    label: formatTime(d.ts),
  }));

  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={formatted} barGap={2}>
          <CartesianGrid strokeDasharray="2 4" strokeOpacity={0.18} vertical={false} />
          <XAxis dataKey="label" tick={{ fontSize: 10, fontFamily: "monospace" }} />
          <YAxis tick={{ fontSize: 10, fontFamily: "monospace" }} allowDecimals={false} />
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
          <Legend wrapperStyle={{ fontFamily: "monospace", fontSize: "11px" }} />
          <Bar dataKey="allowed" stackId="q" fill="#10b981" name="Allowed" radius={[0, 0, 0, 0]} />
          <Bar dataKey="cached" stackId="q" fill="#06b6d4" name="Cached" radius={[0, 0, 0, 0]} />
          <Bar
            dataKey="blocked"
            stackId="q"
            fill="#f43f5e"
            name="Sinkholed"
            radius={[3, 3, 0, 0]}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
