import type { ButtonHTMLAttributes } from "react";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "danger" | "ghost";
  size?: "sm" | "md";
}

export function Button({
  variant = "primary",
  size = "md",
  className = "",
  ...props
}: ButtonProps) {
  const base =
    "inline-flex items-center justify-center gap-2 rounded-md font-mono text-xs font-semibold tracking-wide transition-all disabled:opacity-45 disabled:cursor-not-allowed";
  const sizes = size === "sm" ? "px-2.5 py-1.5 text-[11px]" : "px-3.5 py-2 text-xs";
  const variants = {
    primary:
      "bg-cyan-500 text-slate-950 shadow-sm shadow-cyan-500/20 hover:bg-cyan-400 dark:bg-cyan-400 dark:text-slate-950 dark:hover:bg-cyan-300",
    secondary:
      "border bg-[var(--surface-elevated)] text-[var(--fg)] hover:border-cyan-500/50 hover:bg-[var(--surface-muted)]",
    danger:
      "border border-rose-500/40 bg-rose-500/15 text-rose-600 hover:bg-rose-500 hover:text-white dark:text-rose-300 dark:hover:bg-rose-600 dark:hover:text-white",
    ghost:
      "text-[var(--fg-muted)] hover:bg-[var(--surface-muted)] hover:text-[var(--fg)]",
  }[variant];

  return <button className={`${base} ${sizes} ${variants} ${className}`} {...props} />;
}
