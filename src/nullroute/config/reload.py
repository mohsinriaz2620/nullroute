"""SIGHUP reload handler (POSIX) with graceful fallback on Windows."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import signal
from collections.abc import Callable, Coroutine
from typing import Any

logger = logging.getLogger(__name__)


def register_reload_handler(
    loop: asyncio.AbstractEventLoop,
    on_reload: Callable[[], Coroutine[Any, Any, None]],
) -> None:
    """Register SIGHUP to trigger on_reload without dropping listening sockets."""
    sighup = getattr(signal, "SIGHUP", None)
    if sighup is None:
        return

    def _trigger() -> None:
        logger.info("Received SIGHUP; scheduling config and blocklist reload")
        loop.create_task(on_reload())

    with contextlib.suppress(NotImplementedError):
        loop.add_signal_handler(sighup, _trigger)
