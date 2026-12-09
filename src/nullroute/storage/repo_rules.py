"""SQLite repository for user allow, deny, and regex filtering rules."""

from __future__ import annotations

import time
from dataclasses import dataclass

from nullroute.filtering import UserRulesBundle, normalize_domain, validate_regex
from nullroute.storage.db import Database


@dataclass(slots=True)
class RuleRecord:
    id: int
    kind: str  # "allow" | "deny" | "regex"
    match_type: str  # "exact" | "suffix" | "regex"
    value: str
    comment: str
    enabled: bool
    created_at: float


class RulesRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    async def list_rules(self, kind: str | None = None) -> list[RuleRecord]:
        if kind:
            cur = await self.db.conn.execute(
                "SELECT id, kind, match_type, value, comment, enabled, created_at "
                "FROM rules WHERE kind = ? ORDER BY id DESC",
                (kind,),
            )
        else:
            cur = await self.db.conn.execute(
                "SELECT id, kind, match_type, value, comment, enabled, created_at "
                "FROM rules ORDER BY id DESC"
            )
        rows = await cur.fetchall()
        return [
            RuleRecord(
                id=int(r["id"]),
                kind=str(r["kind"]),
                match_type=str(r["match_type"]),
                value=str(r["value"]),
                comment=str(r["comment"]),
                enabled=bool(r["enabled"]),
                created_at=float(r["created_at"]),
            )
            for r in rows
        ]

    async def add_rule(
        self,
        *,
        kind: str,
        value: str,
        match_type: str = "suffix",
        comment: str = "",
    ) -> RuleRecord:
        if kind == "regex":
            match_type = "regex"
            validate_regex(value)
            clean_val = value
        else:
            norm = normalize_domain(value)
            if norm is None:
                raise ValueError(f"Invalid domain rule: {value}")
            clean_val = norm
            if match_type not in ("exact", "suffix"):
                match_type = "suffix"

        now = time.time()
        cur = await self.db.conn.execute(
            """
            INSERT INTO rules (kind, match_type, value, comment, enabled, created_at)
            VALUES (?, ?, ?, ?, 1, ?)
            """,
            (kind, match_type, clean_val, comment, now),
        )
        await self.db.conn.commit()
        return RuleRecord(
            id=int(cur.lastrowid or 0),
            kind=kind,
            match_type=match_type,
            value=clean_val,
            comment=comment,
            enabled=True,
            created_at=now,
        )

    async def delete_rule(self, rule_id: int) -> bool:
        cur = await self.db.conn.execute("DELETE FROM rules WHERE id = ?", (rule_id,))
        await self.db.conn.commit()
        return cur.rowcount > 0

    async def delete_by_value(self, kind: str, value: str) -> bool:
        clean = value if kind == "regex" else (normalize_domain(value) or value)
        cur = await self.db.conn.execute(
            "DELETE FROM rules WHERE kind = ? AND value = ?",
            (kind, clean),
        )
        await self.db.conn.commit()
        return cur.rowcount > 0

    async def get_user_rules_bundle(self) -> UserRulesBundle:
        rules = await self.list_rules()
        allow_exact: list[str] = []
        allow_suffix: list[str] = []
        deny_exact: list[str] = []
        deny_suffix: list[str] = []
        regex_patterns: list[str] = []
        for r in rules:
            if not r.enabled:
                continue
            if r.kind == "allow":
                if r.match_type == "exact":
                    allow_exact.append(r.value)
                else:
                    allow_suffix.append(r.value)
            elif r.kind == "deny":
                if r.match_type == "exact":
                    deny_exact.append(r.value)
                else:
                    deny_suffix.append(r.value)
            elif r.kind == "regex":
                regex_patterns.append(r.value)
        return UserRulesBundle(
            allow_exact=allow_exact,
            allow_suffix=allow_suffix,
            deny_exact=deny_exact,
            deny_suffix=deny_suffix,
            regex_patterns=regex_patterns,
        )
