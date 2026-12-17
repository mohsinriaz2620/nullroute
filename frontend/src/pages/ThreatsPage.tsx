import { Ban } from "lucide-react";
import { useClearThreats, useCreateRule, useThreats } from "@/api/hooks";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { useToast } from "@/components/ui/Toast";
import { formatDateTime } from "@/lib/format";

const KIND_LABEL: Record<string, string> = {
  tunnelling: "Possible DNS tunnelling",
  dga: "Malware-style random domains",
  flood: "Unusually high query rate",
  bypass: "Possible filter bypass",
};

const SEVERITY_STYLE = {
  high: "border-rose-500/40 bg-rose-500/10 text-rose-500",
  medium: "border-amber-500/40 bg-amber-500/10 text-amber-500",
  low: "border-cyan-500/40 bg-cyan-500/10 text-cyan-600 dark:text-cyan-300",
};

export function ThreatsPage() {
  const { data: threats = [] } = useThreats();
  const clear = useClearThreats();
  const createRule = useCreateRule();
  const { notify } = useToast();

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-black tracking-tight">Threat alerts</h1>
          <p className="text-sm text-[var(--fg-muted)]">
            Suspicious DNS patterns. These are warnings to check, not proof of an infection.
          </p>
        </div>
        {threats.length > 0 && (
          <Button variant="secondary" onClick={() => clear.mutate()}>
            Clear alerts
          </Button>
        )}
      </div>
      <Card>
        {threats.length === 0 ? (
          <p className="py-10 text-center text-sm text-[var(--fg-muted)]">No alerts.</p>
        ) : (
          <ul className="divide-y">
            {threats.map((t) => (
              <li key={t.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`rounded border px-2 py-0.5 text-xs font-bold ${SEVERITY_STYLE[t.severity]}`}
                    >
                      {t.severity}
                    </span>
                    <strong className="text-sm">{KIND_LABEL[t.kind] ?? t.kind}</strong>
                    {t.domain !== "*" && <span className="font-mono text-xs">{t.domain}</span>}
                  </div>
                  <p className="mt-1 break-words text-xs text-[var(--fg-muted)]">
                    {t.client_name ? `${t.client_name} (${t.client_ip})` : t.client_ip},{" "}
                    {formatDateTime(t.ts)}. {t.detail}.
                  </p>
                </div>
                {t.domain !== "*" && (
                  <Button
                    size="sm"
                    variant="danger"
                    onClick={() =>
                      createRule.mutate(
                        {
                          kind: "deny",
                          match_type: "suffix",
                          value: t.domain,
                          comment: "Blocked from a threat alert",
                        },
                        {
                          onSuccess: () => notify(`${t.domain} blocked for everyone`),
                          onError: (err) => notify(err.message, "error"),
                        },
                      )
                    }
                  >
                    <Ban className="h-3.5 w-3.5" /> Block domain
                  </Button>
                )}
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
