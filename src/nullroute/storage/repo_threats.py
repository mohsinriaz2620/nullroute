"""SQLite repository for threat alerts."""

from __future__ import annotations

from typing import Any

from nullroute.storage.db import Database
from nullroute.threats import ThreatEvent


class ThreatsRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    async def insert_batch(self, events: list[ThreatEvent]) -> None:
        await self.db.conn.executemany(
            "INSERT INTO threat_events (ts, client_ip, kind, severity, domain, detail) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            [(e.ts, e.client_ip, e.kind, e.severity, e.domain, e.detail) for e in events],
        )
        await self.db.conn.commit()

    async def list_recent(self, limit: int = 100) -> list[dict[str, Any]]:
        cur = await self.db.conn.execute(
            "SELECT id, ts, client_ip, kind, severity, domain, detail "
            "FROM threat_events ORDER BY id DESC LIMIT ?",
            (limit,),
        )
        return [dict(r) for r in await cur.fetchall()]

    async def clear(self) -> None:
        await self.db.conn.execute("DELETE FROM threat_events")
        await self.db.conn.commit()
