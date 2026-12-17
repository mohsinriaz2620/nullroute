"""Keeps nftables sets in step with devices whose internet is switched off.

DNS blocking stops new lookups; these sets also cut connections that are already open.
The table itself is created by deploy/firewall/nftables-gateway.conf.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable

from nullroute.profiles import ClientProfile

logger = logging.getLogger(__name__)


def build_script(table: str, networks: set[str]) -> str:
    """Build one atomic nft transaction. Networks come from ipaddress, so they are safe to embed."""
    lines = []
    for name, is_v6 in (("blocked4", False), ("blocked6", True)):
        members = sorted(n for n in networks if (":" in n) == is_v6)
        lines.append(f"flush set inet {table} {name}")
        if members:
            lines.append(f"add element inet {table} {name} {{ {', '.join(members)} }}")
    return "\n".join(lines) + "\n"


class GatewayFirewall:
    def __init__(
        self,
        profiles: Callable[[], list[ClientProfile]],
        *,
        table: str = "nullroute_gw",
        interval: float = 10.0,
    ) -> None:
        self._profiles = profiles
        self.table = table
        self.interval = interval
        self._applied: set[str] | None = None
        self._task: asyncio.Task[None] | None = None

    def desired(self) -> set[str]:
        return {
            str(p.network)
            for p in self._profiles()
            if not p.is_paused() and p.policy.internet_off()
        }

    async def sync(self) -> bool:
        """Apply changes, returning False if nft rejected them."""
        want = self.desired()
        if want == self._applied:
            return True
        try:
            proc = await asyncio.create_subprocess_exec(
                "nft", "-f", "-",
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
            )
        except OSError as exc:
            logger.warning("Gateway firewall unavailable: %s", exc)
            return False
        _, err = await proc.communicate(build_script(self.table, want).encode())
        if proc.returncode != 0:
            logger.warning("nft update failed: %s", err.decode(errors="replace").strip())
            return False
        self._applied = want
        logger.info("Gateway firewall now blocks %d device network(s)", len(want))
        return True

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._loop())

    async def _loop(self) -> None:
        while True:
            await self.sync()
            await asyncio.sleep(self.interval)

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
            self._task = None
