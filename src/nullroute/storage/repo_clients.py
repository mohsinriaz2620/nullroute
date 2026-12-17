"""SQLite repository for per-client/subnet filtering profiles."""

from __future__ import annotations

import ipaddress
import json
import time
from dataclasses import dataclass, field
from typing import Any

from nullroute.profiles import ClientProfile, DevicePolicy
from nullroute.storage.db import Database


@dataclass(slots=True)
class ClientProfileRecord:
    id: int
    name: str
    network: str
    blocking_mode: str | None
    extra_lists: list[int]
    paused_until: float | None
    created_at: float
    policy: dict[str, Any] = field(default_factory=dict)

    def to_matcher_profile(self) -> ClientProfile:
        return ClientProfile(
            id=self.id,
            name=self.name,
            network=ipaddress.ip_network(self.network, strict=False),
            blocking_mode=self.blocking_mode,
            extra_lists=tuple(self.extra_lists),
            paused_until=self.paused_until,
            policy=DevicePolicy.from_json(json.dumps(self.policy)),
        )


class ClientsRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    async def list_profiles(self) -> list[ClientProfileRecord]:
        cur = await self.db.conn.execute(
            "SELECT id, name, network, blocking_mode, extra_lists, paused_until, created_at, policy "
            "FROM client_profiles ORDER BY id ASC"
        )
        rows = await cur.fetchall()
        return [
            ClientProfileRecord(
                id=int(r["id"]),
                name=str(r["name"]),
                network=str(r["network"]),
                blocking_mode=r["blocking_mode"],
                extra_lists=list(json.loads(r["extra_lists"] or "[]")),
                paused_until=r["paused_until"],
                created_at=float(r["created_at"]),
                policy=dict(json.loads(r["policy"] or "{}")),
            )
            for r in rows
        ]

    async def add_profile(
        self,
        *,
        name: str,
        network: str,
        blocking_mode: str | None = None,
        extra_lists: list[int] | None = None,
        policy: dict[str, Any] | None = None,
    ) -> ClientProfileRecord:
        net = str(ipaddress.ip_network(network, strict=False))
        now = time.time()
        extras = extra_lists or []
        cur = await self.db.conn.execute(
            """
            INSERT INTO client_profiles (name, network, blocking_mode, extra_lists, created_at, policy)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (name, net, blocking_mode, json.dumps(extras), now, json.dumps(policy or {})),
        )
        await self.db.conn.commit()
        return ClientProfileRecord(
            id=int(cur.lastrowid or 0),
            name=name,
            network=net,
            blocking_mode=blocking_mode,
            extra_lists=extras,
            paused_until=None,
            created_at=now,
            policy=policy or {},
        )

    async def update_profile(
        self,
        profile_id: int,
        *,
        name: str | None = None,
        network: str | None = None,
        blocking_mode: str | None = None,
        clear_blocking_mode: bool = False,
        extra_lists: list[int] | None = None,
        paused_until: float | None = None,
        clear_pause: bool = False,
        policy: dict[str, Any] | None = None,
    ) -> bool:
        sets: list[str] = []
        params: list[Any] = []
        if name is not None:
            sets.append("name = ?")
            params.append(name)
        if network is not None:
            sets.append("network = ?")
            params.append(str(ipaddress.ip_network(network, strict=False)))
        if clear_blocking_mode:
            sets.append("blocking_mode = NULL")
        elif blocking_mode is not None:
            sets.append("blocking_mode = ?")
            params.append(blocking_mode)
        if extra_lists is not None:
            sets.append("extra_lists = ?")
            params.append(json.dumps(extra_lists))
        if policy is not None:
            sets.append("policy = ?")
            params.append(json.dumps(policy))
        if clear_pause:
            sets.append("paused_until = NULL")
        elif paused_until is not None:
            sets.append("paused_until = ?")
            params.append(paused_until)

        if not sets:
            return False
        params.append(profile_id)
        cur = await self.db.conn.execute(
            f"UPDATE client_profiles SET {', '.join(sets)} WHERE id = ?",
            tuple(params),
        )
        await self.db.conn.commit()
        return cur.rowcount > 0

    async def delete_profile(self, profile_id: int) -> bool:
        cur = await self.db.conn.execute(
            "DELETE FROM client_profiles WHERE id = ?", (profile_id,)
        )
        await self.db.conn.commit()
        return cur.rowcount > 0

    async def to_matcher_profiles(self) -> list[ClientProfile]:
        records = await self.list_profiles()
        return [r.to_matcher_profile() for r in records]
