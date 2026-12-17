import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useLogs } from "@/api/hooks";
import type { QueryLogItem } from "@/api/schema";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { DataTable, type Column } from "@/components/ui/DataTable";
import { Modal } from "@/components/ui/Modal";
import { formatDateTime, formatMs, formatQType } from "@/lib/format";

const ACTION_FILTERS = [
  { label: "ALL", value: "" },
  { label: "ALLOWED", value: "ALLOWED" },
  { label: "BLOCKED", value: "BLOCKED" },
  { label: "CNAME-BLK", value: "BLOCKED_CNAME" },
  { label: "CACHED", value: "CACHED" },
  { label: "STALE", value: "STALE" },
  { label: "ERROR", value: "ERROR" },
];

export function LogsPage() {
  const [searchParams] = useSearchParams();
  const [page, setPage] = useState(1);
  const [q, setQ] = useState(searchParams.get("q") ?? "");
  const [action, setAction] = useState("");
  const [client, setClient] = useState("");
  const [selected, setSelected] = useState<QueryLogItem | null>(null);

  const { data } = useLogs({
    page,
    q: q || undefined,
    action: action || undefined,
    client: client || undefined,
  });

  const columns: Column<QueryLogItem>[] = [
    {
      key: "ts",
      header: "Timestamp",
      sortable: true,
      sortValue: (r) => r.ts,
      render: (r) => (
        <span className="font-mono text-[11px] text-[var(--fg-muted)] tabular-nums">
          {formatDateTime(r.ts)}
        </span>
      ),
    },
    {
      key: "qtype",
      header: "RR",
      render: (r) => (
        <span className="rounded border bg-[var(--surface-muted)] px-1.5 py-0.5 font-mono text-[10px] font-bold text-cyan-600 dark:text-cyan-300">
          {formatQType(r.qtype)}
        </span>
      ),
    },
    {
      key: "qname",
      header: "Queried Name",
      sortable: true,
      sortValue: (r) => r.qname,
      render: (r) => <span className="font-mono text-xs font-semibold">{r.qname}</span>,
    },
    {
      key: "client_ip",
      header: "Endpoint / Proto",
      sortable: true,
      sortValue: (r) => r.client_ip,
      render: (r) => (
        <span className="font-mono text-[11px]">
          {r.client_name && <strong>{r.client_name} </strong>}
          {r.client_ip}{" "}
          <span className="text-[10px] uppercase text-[var(--fg-muted)]">[{r.transport}]</span>
        </span>
      ),
    },
    {
      key: "action",
      header: "Verdict",
      render: (r) => <Badge action={r.action} />,
    },
    {
      key: "latency_ms",
      header: "RTT",
      sortable: true,
      sortValue: (r) => r.latency_ms,
      render: (r) => (
        <span className="font-mono text-[11px] tabular-nums">{formatMs(r.latency_ms)}</span>
      ),
    },
  ];

  const totalPages = Math.max(1, Math.ceil((data?.total ?? 0) / 50));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="font-mono text-[10px] font-bold uppercase tracking-widest text-cyan-500">
            SQLITE WAL // RINGBUFFER TELEMETRY
          </div>
          <h1 className="text-xl font-black tracking-tight">Query Telemetry Explorer</h1>
        </div>

        {/* One-Click Verdict Filter Bar */}
        <div className="flex flex-wrap gap-1">
          {ACTION_FILTERS.map((f) => (
            <button
              key={f.label}
              type="button"
              onClick={() => {
                setAction(f.value);
                setPage(1);
              }}
              className={`rounded border px-2.5 py-1 font-mono text-[10px] font-bold transition-colors ${
                action === f.value
                  ? "border-cyan-400 bg-cyan-500/20 text-cyan-600 dark:text-cyan-300"
                  : "bg-[var(--surface)] text-[var(--fg-muted)] hover:text-[var(--fg)]"
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>

      <Card accent="cyan">
        <div className="mb-4 grid gap-3 sm:grid-cols-2">
          <input
            type="search"
            value={q}
            onChange={(e) => {
              setQ(e.target.value);
              setPage(1);
            }}
            placeholder="Substring match on QNAME (e.g. tracker.net)..."
            className="rounded-md border bg-[var(--bg)] px-3 py-2 font-mono text-xs"
          />
          <input
            type="text"
            value={client}
            onChange={(e) => {
              setClient(e.target.value);
              setPage(1);
            }}
            placeholder="Filter by client IP / masked prefix..."
            className="rounded-md border bg-[var(--bg)] px-3 py-2 font-mono text-xs"
          />
        </div>

        <DataTable
          columns={columns}
          rows={data?.items ?? []}
          rowKey={(r, i) => r.id ?? i}
          onRowClick={(r) => setSelected(r)}
        />

        <div className="mt-4 flex items-center justify-between font-mono text-xs text-[var(--fg-muted)]">
          <span>
            PAGE {page} / {totalPages} • {data?.total ?? 0} EVENTS
          </span>
          <div className="flex gap-2">
            <Button
              size="sm"
              variant="secondary"
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
            >
              PREV
            </Button>
            <Button
              size="sm"
              variant="secondary"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
            >
              NEXT
            </Button>
          </div>
        </div>
      </Card>

      <Modal
        open={selected !== null}
        title="Query Decision & CNAME Provenance Trace"
        onClose={() => setSelected(null)}
      >
        {selected && (
          <div className="space-y-3 font-mono text-xs">
            <div className="rounded border bg-[var(--surface-elevated)] p-3">
              <div className="text-[10px] text-[var(--fg-muted)]">QUERIED DOMAIN</div>
              <div className="mt-0.5 text-sm font-bold break-all">{selected.qname}</div>
            </div>

            <div className="grid grid-cols-3 gap-2">
              <div className="rounded border bg-[var(--surface-elevated)] p-2.5">
                <div className="text-[10px] text-[var(--fg-muted)]">VERDICT</div>
                <div className="mt-1">
                  <Badge action={selected.action} />
                </div>
              </div>
              <div className="rounded border bg-[var(--surface-elevated)] p-2.5">
                <div className="text-[10px] text-[var(--fg-muted)]">TRANSPORT</div>
                <div className="mt-1 font-bold uppercase">{selected.transport}</div>
              </div>
              <div className="rounded border bg-[var(--surface-elevated)] p-2.5">
                <div className="text-[10px] text-[var(--fg-muted)]">LATENCY</div>
                <div className="mt-1 font-bold">{formatMs(selected.latency_ms)}</div>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div className="rounded border bg-[var(--surface-elevated)] p-2.5">
                <div className="text-[10px] text-[var(--fg-muted)]">STAGE REASON</div>
                <div className="mt-0.5">{selected.reason}</div>
              </div>
              <div className="rounded border bg-[var(--surface-elevated)] p-2.5">
                <div className="text-[10px] text-[var(--fg-muted)]">MATCHED RULE</div>
                <div className="mt-0.5 text-rose-500">{selected.matched_rule ?? "NONE"}</div>
              </div>
            </div>

            <div className="rounded border bg-[var(--surface-elevated)] p-2.5">
              <div className="text-[10px] text-[var(--fg-muted)]">UPSTREAM RESOLVER</div>
              <div className="mt-0.5">{selected.upstream ?? "LOCAL / SINKHOLE"}</div>
            </div>

            <div className="rounded border bg-[var(--surface-elevated)] p-3">
              <div className="text-[10px] text-[var(--fg-muted)]">OBSERVED CNAME ALIAS CHAIN</div>
              {(selected.cname_chain ?? []).length === 0 ? (
                <div className="mt-1 text-[var(--fg-muted)]">No CNAME hops observed.</div>
              ) : (
                <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                  {(selected.cname_chain ?? []).map((hop, idx) => (
                    <span
                      key={idx}
                      className="rounded border border-amber-500/35 bg-amber-500/10 px-2 py-0.5 text-[11px] text-amber-600 dark:text-amber-300"
                    >
                      #{idx + 1} {hop}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
