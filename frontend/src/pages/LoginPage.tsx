import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { Lock, Radar, ShieldCheck, Terminal } from "lucide-react";
import { ApiError } from "@/api/client";
import { useAuthStatus, useLogin, useSetup } from "@/api/hooks";
import { Button } from "@/components/ui/Button";

export function LoginPage() {
  const { data: status } = useAuthStatus();
  const login = useLogin();
  const setup = useSetup();
  const navigate = useNavigate();

  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);

  const isSetup = Boolean(status?.setup_required);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    const mut = isSetup ? setup : login;
    mut.mutate(
      { username, password },
      {
        onSuccess: () => navigate("/"),
        onError: (err) => {
          if (err instanceof ApiError && err.status === 429) {
            setError("RATE LIMIT TRIGGERED: 5 failed attempts. Wait 60s before retry.");
          } else {
            setError(err instanceof Error ? err.message : "Authentication rejected");
          }
        },
      },
    );
  };

  return (
    <div className="flex min-h-screen items-center justify-center p-4">
      <div className="grid w-full max-w-4xl overflow-hidden rounded-xl border border-cyan-500/30 bg-[var(--surface)] shadow-2xl md:grid-cols-5">
        {/* Left Technical Manifesto Panel */}
        <div className="flex flex-col justify-between border-b bg-slate-950 p-7 text-slate-100 md:col-span-3 md:border-b-0 md:border-r md:border-slate-800">
          <div>
            <div className="inline-flex items-center gap-2 rounded border border-cyan-500/35 bg-cyan-500/10 px-2.5 py-1 font-mono text-[10px] font-bold uppercase tracking-widest text-cyan-300">
              <span>Ø NULLROUTE // 0.0.0.0</span>
            </div>
            <h1 className="mt-5 text-2xl font-black tracking-tight text-white">
              Zero-Trust DNS Sinkhole &amp; Wire Telemetry Plane
            </h1>
            <p className="mt-2 text-xs leading-relaxed text-slate-400">
              Hand-engineered RFC 1035 wire parser with multi-transport encrypted ingress, Phase 2
              CNAME uncloaking, optimistic single-flight LRU cache, and SQLite WAL ring-buffer
              telemetry.
            </p>
          </div>

          <div className="mt-8 grid grid-cols-2 gap-3 font-mono text-[11px]">
            <div className="rounded border border-slate-800 bg-slate-900/80 p-3">
              <div className="flex items-center gap-1.5 font-bold text-cyan-400">
                <Terminal className="h-3.5 w-3.5" /> RFC 1035 WIRE
              </div>
              <div className="mt-1 text-[10px] text-slate-400">
                16-hop pointer cap &amp; zero DNS deps
              </div>
            </div>
            <div className="rounded border border-slate-800 bg-slate-900/80 p-3">
              <div className="flex items-center gap-1.5 font-bold text-emerald-400">
                <ShieldCheck className="h-3.5 w-3.5" /> ENCRYPTED DNS
              </div>
              <div className="mt-1 text-[10px] text-slate-400">
                UDP/53 • TCP/53 • DoT/853 • DoH/443
              </div>
            </div>
            <div className="rounded border border-slate-800 bg-slate-900/80 p-3">
              <div className="flex items-center gap-1.5 font-bold text-amber-400">
                <Radar className="h-3.5 w-3.5" /> CNAME UNCLOAK
              </div>
              <div className="mt-1 text-[10px] text-slate-400">
                Deep alias chain inspection
              </div>
            </div>
            <div className="rounded border border-slate-800 bg-slate-900/80 p-3">
              <div className="flex items-center gap-1.5 font-bold text-rose-400">
                <Lock className="h-3.5 w-3.5" /> ARGON2ID + CSRF
              </div>
              <div className="mt-1 text-[10px] text-slate-400">
                HttpOnly sessions &amp; 429 lockout
              </div>
            </div>
          </div>
        </div>

        {/* Right Operator Authentication Vault */}
        <div className="flex flex-col justify-center p-7 md:col-span-2">
          <div className="mb-6">
            <div className="font-mono text-[10px] font-bold uppercase tracking-widest text-cyan-500">
              {isSetup ? "BOOTSTRAP // FIRST RUN" : "OPERATOR // AUTH"}
            </div>
            <h2 className="mt-1 text-lg font-bold">
              {isSetup ? "Provision Root Operator" : "Unlock Control Deck"}
            </h2>
            <p className="mt-0.5 text-xs text-[var(--fg-muted)]">
              {isSetup
                ? "Set initial Argon2id administrator credentials."
                : "Authenticate with your operator session credentials."}
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label
                htmlFor="username"
                className="mb-1 block font-mono text-[10px] font-bold uppercase tracking-wider text-[var(--fg-muted)]"
              >
                Operator ID
              </label>
              <input
                id="username"
                type="text"
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                className="w-full rounded-md border bg-[var(--bg)] px-3 py-2 font-mono text-sm"
              />
            </div>

            <div>
              <label
                htmlFor="password"
                className="mb-1 block font-mono text-[10px] font-bold uppercase tracking-wider text-[var(--fg-muted)]"
              >
                Passphrase {isSetup && "(>= 8 chars)"}
              </label>
              <input
                id="password"
                type="password"
                required
                minLength={isSetup ? 8 : 1}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-md border bg-[var(--bg)] px-3 py-2 font-mono text-sm"
              />
            </div>

            {error && (
              <div
                role="alert"
                className="rounded-md border border-rose-500/40 bg-rose-500/10 px-3 py-2 font-mono text-[11px] font-semibold text-rose-600 dark:text-rose-300"
              >
                {error}
              </div>
            )}

            <Button type="submit" className="w-full" disabled={login.isPending || setup.isPending}>
              {isSetup ? "INITIALIZE NULLROUTE" : "AUTHENTICATE"}
            </Button>
          </form>
        </div>
      </div>
    </div>
  );
}
