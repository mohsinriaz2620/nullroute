"""SQLite repository for subscribed blocklist sources."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from nullroute.filtering import BlocklistSource
from nullroute.storage.db import Database


@dataclass(slots=True)
class BlocklistRecord:
    id: int
    name: str
    url: str
    fmt: str
    enabled: bool
    domain_count: int
    etag: str | None
    last_modified: str | None
    last_synced_at: float | None
    last_error: str | None
    created_at: float

    def to_loader_source(self) -> BlocklistSource:
        return BlocklistSource(
            id=self.id,
            name=self.name,
            url=self.url,
            fmt=self.fmt,
            enabled=self.enabled,
            etag=self.etag,
            last_modified=self.last_modified,
        )


class ListsRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    async def seed_defaults(self, defaults: list[dict[str, Any]]) -> None:
        cur = await self.db.conn.execute("SELECT COUNT(*) AS c FROM blocklist_sources")
        row = await cur.fetchone()
        if row is not None and int(row["c"]) > 0:
            return
        now = time.time()
        for item in defaults:
            url = str(item.get("url", "")).strip()
            if not url:
                continue
            await self.db.conn.execute(
                """
                INSERT OR IGNORE INTO blocklist_sources
                (name, url, format, enabled, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    str(item.get("name", url)),
                    url,
                    str(item.get("format", "hosts")),
                    1 if item.get("enabled", True) else 0,
                    now,
                ),
            )
        await self.db.conn.commit()

    async def list_sources(self) -> list[BlocklistRecord]:
        cur = await self.db.conn.execute(
            "SELECT id, name, url, format, enabled, domain_count, etag, last_modified, "
            "last_synced_at, last_error, created_at FROM blocklist_sources ORDER BY id ASC"
        )
        rows = await cur.fetchall()
        return [
            BlocklistRecord(
                id=int(r["id"]),
                name=str(r["name"]),
                url=str(r["url"]),
                fmt=str(r["format"]),
                enabled=bool(r["enabled"]),
                domain_count=int(r["domain_count"]),
                etag=r["etag"],
                last_modified=r["last_modified"],
                last_synced_at=r["last_synced_at"],
                last_error=r["last_error"],
                created_at=float(r["created_at"]),
            )
            for r in rows
        ]

    async def add_source(self, *, name: str, url: str, fmt: str = "hosts", enabled: bool = True) -> BlocklistRecord:
        now = time.time()
        cur = await self.db.conn.execute(
            """
            INSERT INTO blocklist_sources (name, url, format, enabled, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (name, url, fmt, 1 if enabled else 0, now),
        )
        await self.db.conn.commit()
        return BlocklistRecord(
            id=int(cur.lastrowid or 0),
            name=name,
            url=url,
            fmt=fmt,
            enabled=enabled,
            domain_count=0,
            etag=None,
            last_modified=None,
            last_synced_at=None,
            last_error=None,
            created_at=now,
        )

    async def update_source(
        self,
        source_id: int,
        *,
        enabled: bool | None = None,
        name: str | None = None,
    ) -> bool:
        sets: list[str] = []
        params: list[Any] = []
        if enabled is not None:
            sets.append("enabled = ?")
            params.append(1 if enabled else 0)
        if name is not None:
            sets.append("name = ?")
            params.append(name)
        if not sets:
            return False
        params.append(source_id)
        cur = await self.db.conn.execute(
            f"UPDATE blocklist_sources SET {', '.join(sets)} WHERE id = ?",
            tuple(params),
        )
        await self.db.conn.commit()
        return cur.rowcount > 0

    async def delete_source(self, source_id: int) -> bool:
        cur = await self.db.conn.execute("DELETE FROM blocklist_sources WHERE id = ?", (source_id,))
        await self.db.conn.commit()
        return cur.rowcount > 0

    async def update_sync_state(
        self,
        source_id: int,
        *,
        domain_count: int | None = None,
        etag: str | None = None,
        last_modified: str | None = None,
        last_error: str | None = None,
        synced_at: float | None = None,
    ) -> None:
        now = synced_at if synced_at is not None else time.time()
        if domain_count is not None:
            await self.db.conn.execute(
                """
                UPDATE blocklist_sources
                SET domain_count = ?, etag = COALESCE(?, etag),
                    last_modified = COALESCE(?, last_modified),
                    last_synced_at = ?, last_error = ?
                WHERE id = ?
                """,
                (domain_count, etag, last_modified, now, last_error, source_id),
            )
        else:
            await self.db.conn.execute(
                """
                UPDATE blocklist_sources
                SET etag = COALESCE(?, etag),
                    last_modified = COALESCE(?, last_modified),
                    last_synced_at = ?, last_error = ?
                WHERE id = ?
                """,
                (etag, last_modified, now, last_error, source_id),
            )
        await self.db.conn.commit()
