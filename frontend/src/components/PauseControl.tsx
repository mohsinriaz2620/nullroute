import { useEffect, useState } from "react";
import { Pause, Play, ShieldAlert, ShieldCheck } from "lucide-react";
import { usePause, useResume } from "@/api/hooks";
import { useToast } from "@/components/ui/Toast";

interface PauseControlProps {
  pausedUntil?: number | null;
}

const DURATIONS = [5, 15, 30, 60];

export function PauseControl({ pausedUntil }: PauseControlProps) {
  const pause = usePause();
  const resume = useResume();
  const { notify } = useToast();
  const [remainingSec, setRemainingSec] = useState(0);
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    const update = () => {
      if (!pausedUntil) {
        setRemainingSec(0);
        return;
      }
      setRemainingSec(Math.max(0, Math.floor(pausedUntil - Date.now() / 1000)));
    };
    update();
    const id = window.setInterval(update, 1000);
    return () => window.clearInterval(id);
  }, [pausedUntil]);

  if (remainingSec > 0) {
    const mins = Math.floor(remainingSec / 60);
    const secs = remainingSec % 60;
    return (
      <div className="inline-flex items-center gap-1.5 rounded-md border border-amber-500/45 bg-amber-500/15 px-2.5 py-1 font-mono text-[11px]">
        <ShieldAlert className="h-3.5 w-3.5 text-amber-400" />
        <span className="font-bold text-amber-700 dark:text-amber-300 tabular-nums">
          BYPASS {mins}:{String(secs).padStart(2, "0")}
        </span>
        <button
          type="button"
          onClick={() =>
            resume.mutate(undefined, {
              onSuccess: () => {
                setMenuOpen(false);
                notify("Sinkhole enforcement armed");
              },
            })
          }
          className="ml-1 inline-flex items-center gap-1 rounded bg-amber-400 px-2 py-0.5 font-bold text-slate-950 hover:bg-amber-300"
        >
          <Play className="h-3 w-3" /> ARM
        </button>
      </div>
    );
  }

  return (
    <div className="relative inline-flex items-center">
      <div className="inline-flex items-center rounded-md border border-emerald-500/35 bg-emerald-500/10">
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 font-mono text-[11px] font-bold text-emerald-700 dark:text-emerald-300">
          <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" />
          ENFORCING
        </span>
        <button
          type="button"
          onClick={() => setMenuOpen((o) => !o)}
          aria-expanded={menuOpen}
          aria-label="Pause sinkhole enforcement"
          className="inline-flex items-center gap-1 border-l border-emerald-500/30 px-2 py-1 font-mono text-[10px] font-semibold text-[var(--fg-muted)] hover:bg-[var(--surface-muted)] hover:text-[var(--fg)]"
        >
          <Pause className="h-3 w-3" /> SUSPEND
        </button>
      </div>

      {menuOpen && (
        <div className="absolute right-0 top-full z-50 mt-1.5 flex items-center gap-1 rounded-md border border-cyan-500/40 bg-[var(--surface)] p-1.5 shadow-xl">
          <span className="px-1.5 font-mono text-[10px] uppercase text-[var(--fg-muted)]">
            Window:
          </span>
          {DURATIONS.map((mins) => (
            <button
              key={mins}
              type="button"
              disabled={pause.isPending}
              onClick={() =>
                pause.mutate(mins, {
                  onSuccess: () => {
                    setMenuOpen(false);
                    notify(`Sinkhole suspended for ${mins}m`);
                  },
                })
              }
              className="rounded border bg-[var(--surface-elevated)] px-2 py-1 font-mono text-[11px] font-bold hover:border-cyan-400 hover:text-cyan-400"
            >
              {mins}m
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
