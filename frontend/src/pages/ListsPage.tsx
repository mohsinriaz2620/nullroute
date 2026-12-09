import { useState, type FormEvent } from "react";
import { Database, Plus, RefreshCw, Trash2 } from "lucide-react";
import {
  useCreateList,
  useDeleteList,
  useLists,
  useSyncLists,
  useToggleList,
} from "@/api/hooks";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Modal } from "@/components/ui/Modal";
import { Toggle } from "@/components/ui/Toggle";
import { useToast } from "@/components/ui/Toast";
import { formatDateTime, formatNumber } from "@/lib/format";

export function ListsPage() {
  const { data: lists = [] } = useLists();
  const createList = useCreateList();
  const toggleList = useToggleList();
  const deleteList = useDeleteList();
  const syncLists = useSyncLists();
  const { notify } = useToast();

  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const [fmt, setFmt] = useState<"hosts" | "adblock">("hosts");

  const totalDomains = lists.reduce((acc, item) => acc + (item.enabled ? item.domain_count : 0), 0);

  const handleAdd = (e: FormEvent) => {
    e.preventDefault();
    createList.mutate(
      { name, url, fmt },
      {
        onSuccess: () => {
          notify("Threat feed registered");
          setName("");
          setUrl("");
          setOpen(false);
        },
        onError: (err) => notify(err.message, "error"),
      },
    );
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="font-mono text-[10px] font-bold uppercase tracking-widest text-cyan-500">
            ETAG / CONDITIONAL HTTP2 SYNC // {formatNumber(totalDomains)} ACTIVE DOMAINS
          </div>
          <h1 className="text-xl font-black tracking-tight">Threat Intelligence Feeds</h1>
        </div>
        <div className="flex gap-2">
          <Button
            variant="secondary"
            disabled={syncLists.isPending}
            onClick={() =>
              syncLists.mutate(undefined, {
                onSuccess: (res) =>
                  notify(`Synced ${res.synced} feeds (${formatNumber(res.total_rules)} rules)`),
                onError: (err) => notify(err.message, "error"),
              })
            }
          >
            <RefreshCw className={`h-3.5 w-3.5 ${syncLists.isPending ? "animate-spin" : ""}`} />
            SYNC ALL FEEDS
          </Button>
          <Button onClick={() => setOpen(true)}>
            <Plus className="h-3.5 w-3.5" /> SUBSCRIBE FEED
          </Button>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {lists.map((item) => (
          <Card key={item.id} accent={item.enabled ? "cyan" : "none"}>
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-start gap-2.5 min-w-0">
                <div className="mt-0.5 rounded border bg-[var(--surface-elevated)] p-2 text-cyan-500">
                  <Database className="h-4 w-4" />
                </div>
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-bold">{item.name}</span>
                    <span className="rounded border bg-[var(--surface-muted)] px-1.5 py-0.5 font-mono text-[10px] font-bold uppercase text-cyan-600 dark:text-cyan-300">
                      {item.fmt}
                    </span>
                    <span className="font-mono text-[10px] text-[var(--fg-muted)]">
                      #{item.id}
                    </span>
                  </div>
                  <div className="mt-1 truncate font-mono text-[11px] text-[var(--fg-muted)]">
                    {item.url}
                  </div>
                </div>
              </div>

              <div className="flex shrink-0 items-center gap-2">
                <Toggle
                  checked={item.enabled}
                  label={`Toggle ${item.name}`}
                  onChange={(enabled) => toggleList.mutate({ id: item.id, enabled })}
                />
                <Button
                  size="sm"
                  variant="ghost"
                  aria-label={`Delete ${item.name}`}
                  onClick={() =>
                    deleteList.mutate(item.id, { onSuccess: () => notify("Feed removed") })
                  }
                >
                  <Trash2 className="h-3.5 w-3.5 text-rose-500" />
                </Button>
              </div>
            </div>

            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t pt-2.5 font-mono text-[11px]">
              <span>
                ENTRIES:{" "}
                <strong className="text-cyan-500 tabular-nums">
                  {formatNumber(item.domain_count)}
                </strong>
              </span>
              <span className="text-[var(--fg-muted)]">
                SYNC: {formatDateTime(item.last_synced_at)}
              </span>
            </div>

            {item.last_error && (
              <div className="mt-2 rounded border border-rose-500/40 bg-rose-500/10 px-2.5 py-1.5 font-mono text-[11px] text-rose-500">
                SYNC FAULT: {item.last_error}
              </div>
            )}
          </Card>
        ))}
      </div>

      <Modal open={open} title="Subscribe Remote Blocklist Feed" onClose={() => setOpen(false)}>
        <form onSubmit={handleAdd} className="space-y-4 font-mono text-xs">
          <div>
            <label className="mb-1 block text-[10px] uppercase text-[var(--fg-muted)]">
              Feed Label
            </label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="OISD / StevenBlack / Custom"
              className="w-full rounded-md border bg-[var(--bg)] px-3 py-2"
            />
          </div>
          <div>
            <label className="mb-1 block text-[10px] uppercase text-[var(--fg-muted)]">
              HTTPS Endpoint URL
            </label>
            <input
              type="url"
              required
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://..."
              className="w-full rounded-md border bg-[var(--bg)] px-3 py-2"
            />
          </div>
          <div>
            <label className="mb-1 block text-[10px] uppercase text-[var(--fg-muted)]">
              Grammar Parser
            </label>
            <select
              value={fmt}
              onChange={(e) => setFmt(e.target.value as "hosts" | "adblock")}
              className="w-full rounded-md border bg-[var(--bg)] px-3 py-2"
            >
              <option value="hosts">HOSTS (0.0.0.0 domain)</option>
              <option value="adblock">ADBLOCK (||domain^ / @@||domain^)</option>
            </select>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setOpen(false)}>
              CANCEL
            </Button>
            <Button type="submit">REGISTER FEED</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
