"""SQLite repository for batch query log persistence, search, and chart aggregates."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any

from nullroute.storage.db import Database


@dataclass(slots=True)
class QueryLogRow:
    ts: float
    client_ip: str
    transport: str
    qname: str
    qtype: int
    action: str
    rcode: int
    reason: str
    matched_rule: str | None
    list_id: int | None
    cname_chain: list[str]
    upstream: str | None
    latency_ms: float


class LogsRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    async def insert_batch(self, rows: list[QueryLogRow]) -> None:
        if not rows:
            return
        async with self.db.transaction() as conn:
            await conn.executemany(
                """
                INSERT INTO query_log (
                    ts, client_ip, transport, qname, qtype, action, rcode,
                    reason, matched_rule, list_id, cname_chain, upstream, latency_ms
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        r.ts,
                        r.client_ip,
                        r.transport,
                        r.qname,
                        r.qtype,
                        r.action,
                        r.rcode,
                        r.reason,
                        r.matched_rule,
                        r.list_id,
                        json.dumps(r.cname_chain),
                        r.upstream,
                        r.latency_ms,
                    )
                    for r in rows
                ],
            )

    async def query_logs(
        self,
        *,
        page: int = 1,
        page_size: int = 50,
        q: str | None = None,
        action: str | None = None,
        client: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        where: list[str] = []
        params: list[Any] = []
        if q:
            where.append("qname LIKE ?")
            params.append(f"%{q.strip().lower()}%")
        if action:
            where.append("action = ?")
            params.append(action.strip().upper())
        if client:
            where.append("client_ip LIKE ?")
            params.append(f"%{client.strip()}%")

        clause = f"WHERE {' AND '.join(where)}" if where else ""
        cnt_cur = await self.db.conn.execute(
            f"SELECT COUNT(*) AS c FROM query_log {clause}", tuple(params)
        )
        cnt_row = await cnt_cur.fetchone()
        total = int(cnt_row["c"]) if cnt_row else 0

        offset = max(0, (page - 1) * page_size)
        cur = await self.db.conn.execute(
            f"""
            SELECT id, ts, client_ip, transport, qname, qtype, action, rcode,
                   reason, matched_rule, list_id, cname_chain, upstream, latency_ms
            FROM query_log {clause}
            ORDER BY id DESC
            LIMIT ? OFFSET ?
            """,
            (*params, page_size, offset),
        )
        rows = await cur.fetchall()
        items = [
            {
                "id": int(r["id"]),
                "ts": float(r["ts"]),
                "client_ip": str(r["client_ip"]),
                "transport": str(r["transport"]),
                "qname": str(r["qname"]),
                "qtype": int(r["qtype"]),
                "action": str(r["action"]),
                "rcode": int(r["rcode"]),
                "reason": str(r["reason"]),
                "matched_rule": r["matched_rule"],
                "list_id": r["list_id"],
                "cname_chain": json.loads(r["cname_chain"] or "[]"),
                "upstream": r["upstream"],
                "latency_ms": float(r["latency_ms"]),
            }
            for r in rows
        ]
        return items, total

    async def seen_devices(self) -> list[dict[str, Any]]:
        """Every client address in the retained log with first/last seen and counts."""
        cur = await self.db.conn.execute(
            """
            SELECT client_ip AS ip, MIN(ts) AS first_seen, MAX(ts) AS last_seen,
                   COUNT(*) AS queries,
                   SUM(action IN ('BLOCKED', 'BLOCKED_CNAME')) AS blocked
            FROM query_log GROUP BY client_ip ORDER BY last_seen DESC LIMIT 500
            """
        )
        return [dict(r) for r in await cur.fetchall()]

    async def delete_older_than(self, cutoff_ts: float) -> int:
        await self.db.conn.execute("DELETE FROM threat_events WHERE ts < ?", (cutoff_ts,))
        cur = await self.db.conn.execute(
            "DELETE FROM query_log WHERE ts < ?", (cutoff_ts,)
        )
        await self.db.conn.commit()
        return cur.rowcount

    async def summary_last_24h(self) -> dict[str, Any]:
        cutoff = time.time() - 86400
        cur = await self.db.conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN action IN ('BLOCKED', 'BLOCKED_CNAME') THEN 1 ELSE 0 END) AS blocked,
                SUM(CASE WHEN action IN ('CACHED', 'STALE') THEN 1 ELSE 0 END) AS cached,
                AVG(latency_ms) AS avg_ms
            FROM query_log
            WHERE ts >= ?
            """,
            (cutoff,),
        )
        row = await cur.fetchone()
        total = int(row["total"] or 0) if row else 0
        blocked = int(row["blocked"] or 0) if row else 0
        cached = int(row["cached"] or 0) if row else 0
        avg_ms = float(row["avg_ms"] or 0.0) if row else 0.0
        return {
            "total": total,
            "blocked": blocked,
            "cached": cached,
            "avg_latency_ms": round(avg_ms, 2),
        }
