interface ToggleProps {
  checked: boolean;
  onChange: (checked: boolean) => void;
  label?: string;
  disabled?: boolean;
}

export function Toggle({ checked, onChange, label, disabled }: ToggleProps) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label ?? "Toggle"}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={`relative inline-flex h-5 w-10 items-center rounded border transition-colors ${
        checked
          ? "border-cyan-400/50 bg-cyan-500/25"
          : "border-[var(--border)] bg-[var(--surface-muted)]"
      } disabled:opacity-50`}
    >
      <span
        className={`inline-block h-3.5 w-3.5 transform rounded-xs transition-transform ${
          checked
            ? "translate-x-5 bg-cyan-400 shadow-xs shadow-cyan-400"
            : "translate-x-1 bg-slate-400 dark:bg-slate-500"
        }`}
      />
    </button>
  );
}
