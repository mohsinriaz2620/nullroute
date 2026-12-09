import { useState, type FormEvent } from "react";
import { Plus, Play, Trash2 } from "lucide-react";
import { useCreateRule, useDeleteRule, useRules, useTestRule } from "@/api/hooks";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { useToast } from "@/components/ui/Toast";

type TabKind = "deny" | "allow" | "regex";

export function RulesPage() {
  const [tab, setTab] = useState<TabKind>("deny");
  const [value, setValue] = useState("");
  const [matchType, setMatchType] = useState<"suffix" | "exact">("suffix");
  const [comment, setComment] = useState("");
  const [testDomain, setTestDomain] = useState("");

  const { data: rules = [] } = useRules(tab);
  const createRule = useCreateRule();
  const deleteRule = useDeleteRule();
  const testRule = useTestRule();
  const { notify } = useToast();

  const handleAdd = (e: FormEvent) => {
    e.preventDefault();
    createRule.mutate(
      {
        kind: tab,
        match_type: tab === "regex" ? "regex" : matchType,
        value,
        comment,
      },
      {
        onSuccess: () => {
          notify("Policy committed to immutable FilterSnapshot");
          setValue("");
          setComment("");
        },
        onError: (err) => notify(err.message, "error"),
      },
    );
  };

  return (
    <div className="space-y-4">
      <div>
        <div className="font-mono text-[10px] font-bold uppercase tracking-widest text-cyan-500">
          FILTERING ENGINE // ATOMIC SNAPSHOT WORKBENCH
        </div>
        <h1 className="text-xl font-black tracking-tight">Policy Rules &amp; Dry-Run Simulator</h1>
      </div>

      <div className="grid gap-5 lg:grid-cols-12">
        {/* Left Workbench Column: Inline Composer + Snapshot Simulator */}
        <div className="space-y-4 lg:col-span-5">
          <Card
            kicker="COMPOSE // NEW POLICY"
            title={`Append ${tab.toUpperCase()} Rule`}
            accent={tab === "allow" ? "emerald" : tab === "regex" ? "amber" : "rose"}
          >
            <form onSubmit={handleAdd} className="space-y-3 font-mono text-xs">
              <div className="grid grid-cols-3 gap-1.5">
                {(["deny", "allow", "regex"] as TabKind[]).map((k) => (
                  <button
                    key={k}
                    type="button"
                    onClick={() => setTab(k)}
                    className={`rounded border py-1.5 font-bold uppercase transition-colors ${
                      tab === k
                        ? "border-cyan-400 bg-cyan-500/20 text-cyan-600 dark:text-cyan-300"
                        : "bg-[var(--surface-elevated)] text-[var(--fg-muted)]"
                    }`}
                  >
                    {k}
                  </button>
                ))}
              </div>

              <div>
                <label className="mb-1 block text-[10px] uppercase text-[var(--fg-muted)]">
                  {tab === "regex" ? "ReDoS-Checked Regex Pattern" : "Target Domain"}
                </label>
                <input
                  type="text"
                  required
                  value={value}
                  onChange={(e) => setValue(e.target.value)}
                  placeholder={
                    tab === "regex" ? "^pixel-[0-9]+\\.example\\.org$" : "telemetry.vendor.net"
                  }
                  className="w-full rounded-md border bg-[var(--bg)] px-3 py-2 text-xs"
                />
              </div>

              {tab !== "regex" && (
                <div>
                  <label className="mb-1 block text-[10px] uppercase text-[var(--fg-muted)]">
                    Matching Semantics
                  </label>
                  <select
                    value={matchType}
                    onChange={(e) => setMatchType(e.target.value as "suffix" | "exact")}
                    className="w-full rounded-md border bg-[var(--bg)] px-3 py-2 text-xs"
                  >
                    <option value="suffix">*.domain (Suffix &amp; all subdomains)</option>
                    <option value="exact">=domain (Exact hostname only)</option>
                  </select>
                </div>
              )}

              <div>
                <label className="mb-1 block text-[10px] uppercase text-[var(--fg-muted)]">
                  Operator Note
                </label>
                <input
                  type="text"
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                  placeholder="Optional ticket or reason..."
                  className="w-full rounded-md border bg-[var(--bg)] px-3 py-2 text-xs"
                />
              </div>

              <Button type="submit" className="w-full" disabled={createRule.isPending}>
                <Plus className="h-3.5 w-3.5" /> COMMIT TO SNAPSHOT
              </Button>
            </form>
          </Card>

          <Card kicker="SIMULATOR // DRY RUN" title="Evaluate Domain Against Active Snapshot">
            <form
              className="flex gap-2"
              onSubmit={(e) => {
                e.preventDefault();
                if (testDomain.trim()) testRule.mutate(testDomain.trim());
              }}
            >
              <input
                type="text"
                value={testDomain}
                onChange={(e) => setTestDomain(e.target.value)}
                placeholder="sub.ads.example.com"
                className="flex-1 rounded-md border bg-[var(--bg)] px-3 py-2 font-mono text-xs"
              />
              <Button type="submit" variant="secondary" disabled={testRule.isPending}>
                <Play className="h-3.5 w-3.5" /> PROBE
              </Button>
            </form>

            {testRule.data && (
              <div className="mt-3 space-y-1.5 rounded-md border bg-[var(--surface-elevated)] p-3 font-mono text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-bold">{testRule.data.domain}</span>
                  <Badge action={testRule.data.blocked ? "BLOCKED" : "ALLOWED"} />
                </div>
                <div className="text-[11px] text-[var(--fg-muted)]">
                  STAGE: <strong className="text-[var(--fg)]">{testRule.data.stage}</strong>
                  {testRule.data.matched_rule && (
                    <>
                      {" "}
                      • RULE: <strong className="text-cyan-400">{testRule.data.matched_rule}</strong>
                    </>
                  )}
                </div>
              </div>
            )}
          </Card>
        </div>

        {/* Right Column: Active Rule Matrix */}
        <Card
          kicker={`ACTIVE TABLE // ${tab.toUpperCase()}`}
          title={`Compiled ${tab.toUpperCase()} Rules (${rules.length})`}
          className="lg:col-span-7"
        >
          {rules.length === 0 ? (
            <div className="rounded-md border border-dashed bg-[var(--surface-elevated)] py-12 text-center font-mono text-xs text-[var(--fg-muted)]">
              0 custom {tab} rules defined.
            </div>
          ) : (
            <div className="divide-y rounded-md border bg-[var(--surface-elevated)] font-mono text-xs">
              {rules.map((r) => (
                <div
                  key={r.id}
                  className="flex items-center justify-between gap-3 px-3.5 py-2.5 hover:bg-[var(--surface-muted)]/60"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="rounded border bg-[var(--surface-muted)] px-1.5 py-0.5 text-[10px] font-bold uppercase text-cyan-600 dark:text-cyan-300">
                        {r.match_type === "suffix" ? "*.SUFFIX" : r.match_type.toUpperCase()}
                      </span>
                      <span className="truncate font-bold">{r.value}</span>
                    </div>
                    {r.comment && (
                      <div className="mt-0.5 text-[11px] text-[var(--fg-muted)]">// {r.comment}</div>
                    )}
                  </div>
                  <Button
                    size="sm"
                    variant="ghost"
                    aria-label={`Delete rule ${r.value}`}
                    onClick={() =>
                      deleteRule.mutate(r.id, { onSuccess: () => notify("Rule purged") })
                    }
                  >
                    <Trash2 className="h-3.5 w-3.5 text-rose-500" />
                  </Button>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
