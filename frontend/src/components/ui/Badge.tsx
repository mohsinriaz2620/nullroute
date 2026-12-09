interface BadgeProps {
  action: string;
}

export function Badge({ action }: BadgeProps) {
  const upper = action.toUpperCase();
  let pill =
    "border-slate-400/30 bg-slate-500/10 text-slate-700 dark:text-slate-300";
  let dot = "bg-slate-400";
  let label = upper;

  if (upper === "ALLOWED") {
    pill =
      "border-emerald-500/35 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300";
    dot = "bg-emerald-400";
  } else if (upper === "BLOCKED") {
    pill = "border-rose-500/35 bg-rose-500/10 text-rose-700 dark:text-rose-300";
    dot = "bg-rose-500";
  } else if (upper === "BLOCKED_CNAME") {
    pill = "border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-300";
    dot = "bg-amber-400";
    label = "CNAME_BLOCKED";
  } else if (upper === "CACHED" || upper === "STALE") {
    pill = "border-cyan-500/35 bg-cyan-500/10 text-cyan-700 dark:text-cyan-300";
    dot = "bg-cyan-400";
  } else if (upper === "ERROR") {
    pill = "border-fuchsia-500/35 bg-fuchsia-500/10 text-fuchsia-700 dark:text-fuchsia-300";
    dot = "bg-fuchsia-400";
  }

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded border px-2 py-0.5 font-mono text-[10px] font-bold tracking-wider ${pill}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${dot}`} />
      {label}
    </span>
  );
}
