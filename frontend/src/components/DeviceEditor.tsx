import { useState, type FormEvent } from "react";
import { useCategories, useCreateClient, useLists, useUpdateClient } from "@/api/hooks";
import type { DevicePolicy } from "@/api/schema";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";

export interface DeviceDraft {
  id?: number;
  name: string;
  network: string;
  blocking_mode?: string | null;
  extra_lists?: number[];
  policy: DevicePolicy;
}

type Schedule = NonNullable<DevicePolicy["schedule"]>;

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const EVERY_DAY = [0, 1, 2, 3, 4, 5, 6];
const FIELD = "w-full rounded-md border bg-[var(--bg)] px-3 py-2 text-sm";
const LABEL = "mb-1 block text-xs font-semibold";

const PRESETS: { label: string; patch: Partial<DevicePolicy> }[] = [
  {
    label: "Kids",
    patch: {
      allow_only: false,
      categories: ["adult", "social", "tiktok", "bypass"],
      schedule: { days: EVERY_DAY, start: "22:00", end: "07:00", action: "block_all" },
    },
  },
  {
    label: "Lab class",
    patch: {
      allow_only: false,
      categories: ["adult", "bypass", "gaming", "social", "streaming", "tiktok", "youtube"],
      schedule: null,
    },
  },
  { label: "Exam", patch: { allow_only: true, schedule: null } },
];

const toLines = (text: string) => text.split(/[\s,]+/).filter(Boolean);
const toggled = <T,>(items: T[], item: T) =>
  items.includes(item) ? items.filter((i) => i !== item) : [...items, item];

export function DeviceEditor({ draft, onClose }: { draft: DeviceDraft; onClose: () => void }) {
  const { data: categories = [] } = useCategories();
  const { data: lists = [] } = useLists();
  const createClient = useCreateClient();
  const updateClient = useUpdateClient();
  const { notify } = useToast();

  const [name, setName] = useState(draft.name);
  const [network, setNetwork] = useState(draft.network);
  const [mode, setMode] = useState(draft.blocking_mode ?? "");
  const [extraLists, setExtraLists] = useState(draft.extra_lists ?? []);
  const [policy, setPolicy] = useState<DevicePolicy>(draft.policy);
  const [blocked, setBlocked] = useState((draft.policy.block_domains ?? []).join("\n"));
  const [allowed, setAllowed] = useState((draft.policy.allow_domains ?? []).join("\n"));

  const patch = (p: Partial<DevicePolicy>) => setPolicy((old) => ({ ...old, ...p }));
  const schedule = policy.schedule ?? null;
  const patchSchedule = (p: Partial<Schedule>) =>
    schedule && patch({ schedule: { ...schedule, ...p } });

  const save = (e: FormEvent) => {
    e.preventDefault();
    const payload = {
      name,
      network,
      blocking_mode: mode || null,
      extra_lists: extraLists,
      policy: { ...policy, block_domains: toLines(blocked), allow_domains: toLines(allowed) },
    };
    const done = {
      onSuccess: () => {
        notify(`${name} saved`);
        onClose();
      },
      onError: (err: Error) => notify(err.message, "error"),
    };
    if (draft.id === undefined) createClient.mutate(payload, done);
    else updateClient.mutate({ id: draft.id, clear_blocking_mode: !mode, ...payload }, done);
  };

  return (
    <Modal open title={draft.id === undefined ? "Add device" : `Edit ${draft.name}`} onClose={onClose}>
      <form onSubmit={save} className="max-h-[70vh] space-y-4 overflow-y-auto pr-1">
        <div className="grid gap-3 sm:grid-cols-2">
          <label>
            <span className={LABEL}>Name</span>
            <input required value={name} onChange={(e) => setName(e.target.value)} placeholder="Ali's laptop" className={FIELD} />
          </label>
          <label>
            <span className={LABEL}>IP address or range</span>
            <input required value={network} onChange={(e) => setNetwork(e.target.value)} placeholder="192.168.1.25" className={FIELD} />
          </label>
        </div>

        <div>
          <span className={LABEL}>Start from a preset</span>
          <div className="flex flex-wrap gap-2">
            {PRESETS.map((p) => (
              <Button key={p.label} type="button" size="sm" variant="secondary" onClick={() => patch(p.patch)}>
                {p.label}
              </Button>
            ))}
          </div>
        </div>

        <fieldset>
          <legend className={LABEL}>Block these categories</legend>
          <div className="grid gap-1.5 text-sm sm:grid-cols-2">
            {categories.map((c) => (
              <label key={c.id} className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={(policy.categories ?? []).includes(c.id)}
                  onChange={() => patch({ categories: toggled(policy.categories ?? [], c.id) })}
                />
                {c.label}
              </label>
            ))}
          </div>
        </fieldset>

        <div className="grid gap-3 sm:grid-cols-2">
          <label>
            <span className={LABEL}>Blocked sites, one per line</span>
            <textarea rows={3} value={blocked} onChange={(e) => setBlocked(e.target.value)} placeholder="example.com" className={FIELD} />
          </label>
          <label>
            <span className={LABEL}>Always allowed sites</span>
            <textarea rows={3} value={allowed} onChange={(e) => setAllowed(e.target.value)} placeholder="lms.example.edu" className={FIELD} />
          </label>
        </div>

        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={policy.allow_only ?? false} onChange={(e) => patch({ allow_only: e.target.checked })} />
          Exam mode: block everything except the allowed sites
        </label>

        <fieldset className="space-y-2">
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={schedule !== null}
              onChange={(e) =>
                patch({
                  schedule: e.target.checked
                    ? { days: EVERY_DAY, start: "22:00", end: "07:00", action: "block_all" }
                    : null,
                })
              }
            />
            Use a schedule
          </label>
          {schedule && (
            <div className="space-y-2 rounded-md border p-3">
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <select aria-label="Schedule action" value={schedule.action} onChange={(e) => patchSchedule({ action: e.target.value as Schedule["action"] })} className="rounded-md border bg-[var(--bg)] px-2 py-1.5">
                  <option value="block_all">Turn internet off</option>
                  <option value="rules">Apply these rules only</option>
                </select>
                from
                <input type="time" required aria-label="Start time" value={schedule.start} onChange={(e) => patchSchedule({ start: e.target.value })} className="rounded-md border bg-[var(--bg)] px-2 py-1" />
                to
                <input type="time" required aria-label="End time" value={schedule.end} onChange={(e) => patchSchedule({ end: e.target.value })} className="rounded-md border bg-[var(--bg)] px-2 py-1" />
              </div>
              <div className="flex flex-wrap gap-3 text-sm">
                {DAYS.map((day, i) => (
                  <label key={day} className="flex items-center gap-1">
                    <input type="checkbox" checked={schedule.days.includes(i)} onChange={() => patchSchedule({ days: toggled(schedule.days, i) })} />
                    {day}
                  </label>
                ))}
              </div>
            </div>
          )}
        </fieldset>

        <details>
          <summary className="cursor-pointer text-xs font-semibold">Advanced</summary>
          <div className="mt-2 space-y-3">
            <label className="block">
              <span className={LABEL}>Reply for blocked sites</span>
              <select value={mode} onChange={(e) => setMode(e.target.value)} className={FIELD}>
                <option value="">Same as everyone</option>
                <option value="null">NULL (0.0.0.0)</option>
                <option value="nxdomain">NXDOMAIN</option>
                <option value="refused">REFUSED</option>
                <option value="nodata">NODATA</option>
                <option value="custom">Custom IP</option>
              </select>
            </label>
            {lists.some((l) => !l.enabled) && (
              <fieldset>
                <legend className={LABEL}>Extra blocklists (download them with Sync on Feeds)</legend>
                {lists
                  .filter((l) => !l.enabled)
                  .map((l) => (
                    <label key={l.id} className="flex items-center gap-2 text-sm">
                      <input type="checkbox" checked={extraLists.includes(l.id)} onChange={() => setExtraLists(toggled(extraLists, l.id))} />
                      {l.name}
                    </label>
                  ))}
              </fieldset>
            )}
          </div>
        </details>

        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={createClient.isPending || updateClient.isPending}>
            Save
          </Button>
        </div>
      </form>
    </Modal>
  );
}
