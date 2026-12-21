"""Longest-prefix IP client profile matcher."""

from __future__ import annotations

import ipaddress
import time
from dataclasses import dataclass, field

from nullroute.profiles.policy import DevicePolicy

type IPNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network
type IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address


@dataclass(slots=True)
class ClientProfile:
    id: int
    name: str
    network: IPNetwork
    blocking_mode: str | None = None  # None means inherit global default
    extra_lists: tuple[int, ...] = ()
    paused_until: float | None = None  # Unix timestamp (time.time())
    policy: DevicePolicy = field(default_factory=DevicePolicy)

    def is_paused(self, now: float | None = None) -> bool:
        if self.paused_until is None:
            return False
        current = now if now is not None else time.time()
        return current < self.paused_until


@dataclass(slots=True)
class _CompiledProfiles:
    v4: list[ClientProfile] = field(default_factory=list)
    v6: list[ClientProfile] = field(default_factory=list)


class ProfileMatcher:
    """Matches client IP addresses to the most specific CIDR profile."""

    def __init__(self, profiles: list[ClientProfile] | None = None) -> None:
        self._compiled = _CompiledProfiles()
        if profiles:
            self.reload(profiles)

    def reload(self, profiles: list[ClientProfile]) -> None:
        v4 = [p for p in profiles if p.network.version == 4]
        v6 = [p for p in profiles if p.network.version == 6]
        v4.sort(key=lambda p: p.network.prefixlen, reverse=True)
        v6.sort(key=lambda p: p.network.prefixlen, reverse=True)
        self._compiled = _CompiledProfiles(v4=v4, v6=v6)

    def all(self) -> list[ClientProfile]:
        return [*self._compiled.v4, *self._compiled.v6]

    def match(self, ip: IPAddress | str) -> ClientProfile | None:
        addr = ipaddress.ip_address(ip) if isinstance(ip, str) else ip
        compiled = self._compiled
        candidates = compiled.v4 if addr.version == 4 else compiled.v6
        for prof in candidates:
            if addr in prof.network:
                return prof
        return None
