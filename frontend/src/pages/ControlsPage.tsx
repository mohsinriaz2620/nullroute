import { useCategories, useSetCategories } from "@/api/hooks";
import { Card } from "@/components/ui/Card";
import { useToast } from "@/components/ui/Toast";
import { Toggle } from "@/components/ui/Toggle";

export function ControlsPage() {
  const { data: categories = [] } = useCategories();
  const setCategories = useSetCategories();
  const { notify } = useToast();

  const toggle = (id: string, label: string, on: boolean) => {
    const enabled = categories.filter((c) => (c.id === id ? on : c.enabled)).map((c) => c.id);
    setCategories.mutate(enabled, {
      onSuccess: () => notify(`${label} ${on ? "blocked" : "unblocked"} for everyone`),
      onError: (err) => notify(err.message, "error"),
    });
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-black tracking-tight">Block for everyone</h1>
        <p className="text-sm text-[var(--fg-muted)]">
          These switches apply to every device. To block something on one device, use Devices.
        </p>
      </div>
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {categories.map((c) => (
          <Card key={c.id} accent={c.enabled ? "rose" : "none"}>
            <div className="flex items-center justify-between gap-3">
              <h2 className="font-bold">{c.label}</h2>
              <Toggle
                checked={c.enabled}
                label={`Block ${c.label}`}
                disabled={setCategories.isPending}
                onChange={(on) => toggle(c.id, c.label, on)}
              />
            </div>
            <p className="mt-2 text-xs text-[var(--fg-muted)]" title={c.domains.join(", ")}>
              {c.domains.slice(0, 3).join(", ")}
              {c.domains.length > 3 && ` and ${c.domains.length - 3} more`}
            </p>
          </Card>
        ))}
      </div>
    </div>
  );
}
