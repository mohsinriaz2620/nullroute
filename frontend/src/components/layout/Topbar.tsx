import { useState, type FormEvent } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import {
  Activity,
  Cpu,
  Database,
  LogOut,
  Moon,
  Network,
  Radar,
  Search,
  ShieldAlert,
  ShieldCheck,
  Sliders,
  Sun,
  Terminal,
} from "lucide-react";
import { useLogout } from "@/api/hooks";
import { PauseControl } from "@/components/PauseControl";
import { useTheme } from "@/hooks/useTheme";

const NAV_ITEMS = [
  { to: "/", label: "Overview", icon: Activity },
  { to: "/logs", label: "Telemetry", icon: Terminal },
  { to: "/controls", label: "Controls", icon: ShieldCheck },
  { to: "/clients", label: "Devices", icon: Network },
  { to: "/threats", label: "Threats", icon: ShieldAlert },
  { to: "/rules", label: "Policies", icon: Sliders },
  { to: "/lists", label: "Feeds", icon: Database },
  { to: "/diagnostics", label: "Wire Lab", icon: Radar },
  { to: "/settings", label: "System", icon: Cpu },
];

interface TopbarProps {
  username?: string | null;
  pausedUntil?: number | null;
}

export function Topbar({ username, pausedUntil }: TopbarProps) {
  const { theme, toggle } = useTheme();
  const logout = useLogout();
  const navigate = useNavigate();
  const [search, setSearch] = useState("");

  const handleSearch = (e: FormEvent) => {
    e.preventDefault();
    const q = search.trim();
    if (q) {
      navigate(`/logs?q=${encodeURIComponent(q)}`);
      setSearch("");
    }
  };

  return (
    <header className="sticky top-0 z-40 border-b bg-[var(--surface)]/95 backdrop-blur-md">
      <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-2.5 md:px-6">
        {/* Brand Identity */}
        <div className="flex items-center gap-3">
          <div className="relative flex h-9 w-9 items-center justify-center rounded-md border border-cyan-400/50 bg-slate-950 text-cyan-400 shadow-xs shadow-cyan-500/25">
            <span className="font-mono text-xs font-black tracking-tighter">Ø</span>
            <span className="absolute -right-0.5 -top-0.5 h-2 w-2 rounded-full bg-rose-500" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="font-mono text-sm font-black uppercase tracking-wider text-[var(--fg)]">
                NullRoute
              </span>
              <span className="rounded border border-cyan-500/30 bg-cyan-500/10 px-1.5 py-0.5 font-mono text-[9px] font-bold text-cyan-600 dark:text-cyan-300">
                0.0.0.0
              </span>
            </div>
            <div className="font-mono text-[10px] text-[var(--fg-muted)]">
              DNS SINKHOLE // RFC 1035
            </div>
          </div>
        </div>

        {/* Horizontal Primary Command Navigation */}
        <nav
          aria-label="Primary navigation"
          className="order-3 flex w-full items-center gap-1 overflow-x-auto border-t pt-2 lg:order-2 lg:w-auto lg:border-t-0 lg:pt-0"
        >
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `inline-flex shrink-0 items-center gap-1.5 rounded-md px-2.5 py-1.5 font-mono text-xs font-semibold transition-all ${
                  isActive
                    ? "border border-cyan-500/40 bg-cyan-500/15 text-cyan-700 dark:text-cyan-300"
                    : "border border-transparent text-[var(--fg-muted)] hover:bg-[var(--surface-muted)] hover:text-[var(--fg)]"
                }`
              }
            >
              <Icon className="h-3.5 w-3.5" />
              {label}
            </NavLink>
          ))}
        </nav>

        {/* Right Controls: Quick Domain Jump + Enforcement State + Theme + Operator */}
        <div className="order-2 flex items-center gap-2 lg:order-3">
          <form onSubmit={handleSearch} className="relative hidden sm:block">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--fg-muted)]" />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Trace domain..."
              aria-label="Search queried domains"
              className="w-40 rounded-md border bg-[var(--bg)] py-1 pl-8 pr-2.5 font-mono text-xs text-[var(--fg)] placeholder:text-[var(--fg-muted)] focus:w-52 transition-all"
            />
          </form>

          <PauseControl pausedUntil={pausedUntil} />

          <button
            type="button"
            onClick={toggle}
            aria-label="Toggle color theme"
            className="rounded-md border bg-[var(--surface-elevated)] p-1.5 text-[var(--fg-muted)] hover:border-cyan-500/40 hover:text-[var(--fg)]"
          >
            {theme === "dark" ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
          </button>

          {username && (
            <span className="hidden rounded border bg-[var(--surface-elevated)] px-2 py-1 font-mono text-[10px] font-semibold text-[var(--fg-muted)] xl:inline">
              OP:{username}
            </span>
          )}

          <button
            type="button"
            onClick={() => logout.mutate(undefined, { onSuccess: () => navigate("/login") })}
            aria-label="Sign out"
            className="rounded-md border bg-[var(--surface-elevated)] p-1.5 text-[var(--fg-muted)] hover:border-rose-500/50 hover:text-rose-500"
          >
            <LogOut className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </header>
  );
}
