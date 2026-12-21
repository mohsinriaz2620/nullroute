"""Per-device policy: own block/allow rules, categories, exam mode, and schedules."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from nullroute.filtering.categories import category_domains
from nullroute.filtering.engine import FilterVerdict
from nullroute.filtering.normalize import normalize_domain
from nullroute.filtering.suffixset import SuffixSet


def _minutes(hhmm: str) -> int:
    hours, minutes = hhmm.split(":")
    return int(hours) * 60 + int(minutes)


@dataclass(frozen=True, slots=True)
class Schedule:
    """Weekly window in server local time. Days use Monday=0; windows may cross midnight."""

    days: tuple[int, ...]
    start: str
    end: str
    action: str = "block_all"  # "block_all": internet off | "rules": device rules apply only now

    def is_active(self, now: datetime) -> bool:
        minute = now.hour * 60 + now.minute
        start, end = _minutes(self.start), _minutes(self.end)
        today = now.weekday() in self.days
        if start < end:
            return today and start <= minute < end
        yesterday = (now.weekday() - 1) % 7 in self.days
        return (today and minute >= start) or (yesterday and minute < end)


@dataclass(slots=True)
class DevicePolicy:
    block_domains: tuple[str, ...] = ()
    allow_domains: tuple[str, ...] = ()
    categories: tuple[str, ...] = ()
    allow_only: bool = False  # exam mode: only allow_domains resolve
    block_all: bool = False  # internet off
    schedule: Schedule | None = None
    _deny: SuffixSet = field(init=False, repr=False)
    _allow: SuffixSet = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._deny = SuffixSet({*self.block_domains, *category_domains(self.categories)})
        self._allow = SuffixSet(self.allow_domains)

    @classmethod
    def from_json(cls, raw: str | None) -> DevicePolicy:
        data: dict[str, Any] = json.loads(raw or "{}")
        sched = data.get("schedule")
        return cls(
            block_domains=tuple(data.get("block_domains", ())),
            allow_domains=tuple(data.get("allow_domains", ())),
            categories=tuple(data.get("categories", ())),
            allow_only=bool(data.get("allow_only", False)),
            block_all=bool(data.get("block_all", False)),
            schedule=Schedule(
                tuple(sched["days"]), sched["start"], sched["end"], sched.get("action", "block_all")
            )
            if sched
            else None,
        )

    def internet_off(self, now: datetime | None = None) -> bool:
        if self.block_all:
            return True
        sched = self.schedule
        return (
            sched is not None
            and sched.action == "block_all"
            and sched.is_active(now or datetime.now())
        )

    def check(self, qname: str, now: datetime | None = None) -> FilterVerdict | None:
        """Return a verdict, or None when the global rules should decide."""
        if self.internet_off(now):
            return FilterVerdict(True, stage="device_internet_off", matched_rule="*")
        norm = normalize_domain(qname)
        if norm is None:
            return None
        sched = self.schedule
        rules_active = (
            sched is None or sched.action != "rules" or sched.is_active(now or datetime.now())
        )
        rule = self._allow.match(norm)
        if rule is not None:
            return FilterVerdict(False, allowlisted=True, stage="device_allow", matched_rule=rule)
        if not rules_active:
            return None
        if self.allow_only:
            return FilterVerdict(True, stage="device_exam_mode", matched_rule="*")
        rule = self._deny.match(norm)
        if rule is not None:
            return FilterVerdict(True, stage="device_rule", matched_rule=rule)
        return None
