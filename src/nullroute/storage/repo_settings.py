"""SQLite key-value repository for persisted runtime settings overrides."""

from __future__ import annotations

import json
from typing import Any

from nullroute.storage.db import Database


class SettingsRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    async def get_all(self) -> dict[str, Any]:
        cur = await self.db.conn.execute("SELECT key, value FROM settings")
        rows = await cur.fetchall()
        out: dict[str, Any] = {}
        for r in rows:
            try:
                out[str(r["key"])] = json.loads(str(r["value"]))
            except json.JSONDecodeError:
                out[str(r["key"])] = str(r["value"])
        return out

    async def set_many(self, values: dict[str, Any]) -> None:
        if not values:
            return
        async with self.db.transaction() as conn:
            await conn.executemany(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                [(k, json.dumps(v)) for k, v in values.items()],
            )
