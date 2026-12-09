import type { ReactNode } from "react";

interface CardProps {
  title?: string;
  subtitle?: string;
  kicker?: string;
  accent?: "none" | "cyan" | "emerald" | "rose" | "amber" | "violet";
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}

const ACCENT_BAR: Record<NonNullable<CardProps["accent"]>, string> = {
  none: "",
  cyan: "border-t-2 border-t-cyan-400",
  emerald: "border-t-2 border-t-emerald-400",
  rose: "border-t-2 border-t-rose-500",
  amber: "border-t-2 border-t-amber-400",
  violet: "border-t-2 border-t-violet-400",
};

export function Card({
  title,
  subtitle,
  kicker,
  accent = "none",
  action,
  children,
  className = "",
}: CardProps) {
  return (
    <section
      className={`relative rounded-lg border bg-[var(--surface)] p-4 shadow-sm transition-colors ${ACCENT_BAR[accent]} ${className}`}
    >
      {(title || kicker || action) && (
        <header className="mb-3.5 flex flex-wrap items-start justify-between gap-2">
          <div>
            {kicker && (
              <div className="font-mono text-[10px] font-semibold uppercase tracking-widest text-cyan-600 dark:text-cyan-400">
                {kicker}
              </div>
            )}
            {title && (
              <h2 className="text-sm font-bold tracking-tight text-[var(--fg)]">{title}</h2>
            )}
            {subtitle && <p className="mt-0.5 text-xs text-[var(--fg-muted)]">{subtitle}</p>}
          </div>
          {action}
        </header>
      )}
      {children}
    </section>
  );
}
