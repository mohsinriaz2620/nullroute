import { Outlet } from "react-router-dom";
import { useSummary } from "@/api/hooks";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";

interface AppShellProps {
  username?: string | null;
}

export function AppShell({ username }: AppShellProps) {
  const { data: summary } = useSummary();
  return (
    <div className="flex min-h-screen flex-col bg-transparent text-[var(--fg)]">
      <Topbar username={username} pausedUntil={summary?.paused_until} />
      <Sidebar summary={summary} />
      <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 md:px-6">
        <Outlet />
      </main>
      <footer className="border-t bg-[var(--surface)]/80 px-4 py-3 font-mono text-[11px] text-[var(--fg-muted)] md:px-6">
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-2">
          <span>NULLROUTE // CUSTOM RFC 1035 DNS SINKHOLE &amp; TELEMETRY PLANE</span>
          <span>ZERO-DEPENDENCY WIRE ENGINE • CNAME UNCLOAKING • SQLITE WAL</span>
        </div>
      </footer>
    </div>
  );
}
