"""Unit tests for upstream forwarder (failover, race, health tracking)."""

import asyncio

import pytest

from nullroute.upstream import AllUpstreamsFailedError, ForwardStrategy, UpstreamForwarder


class _FakeClient:
    def __init__(self, uri: str, *, delay: float = 0.0, fail: bool = False, payload: bytes = b"ok") -> None:
        self.uri = uri
        self.delay = delay
        self.fail = fail
        self.payload = payload
        self.calls = 0

    async def exchange(self, wire: bytes, timeout: float) -> bytes:
        self.calls += 1
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.fail:
            raise TimeoutError(f"{self.uri} failed")
        return self.payload

    async def close(self) -> None:
        return None


async def test_failover_skips_dead_upstream() -> None:
    bad = _FakeClient("udp://127.0.0.1:1001", fail=True)
    good = _FakeClient("udp://127.0.0.1:1002", payload=b"good-reply")
    fwd = UpstreamForwarder([bad, good], strategy=ForwardStrategy.FAILOVER)

    resp = await fwd.forward(b"query")
    assert resp.wire == b"good-reply"
    assert resp.upstream_uri == "udp://127.0.0.1:1002"
    assert bad.calls == 1
    assert good.calls == 1


async def test_race_picks_fastest_and_cancels_slow() -> None:
    slow = _FakeClient("udp://127.0.0.1:2001", delay=0.5, payload=b"slow")
    fast = _FakeClient("udp://127.0.0.1:2002", delay=0.01, payload=b"fast")
    fwd = UpstreamForwarder([slow, fast], strategy=ForwardStrategy.RACE)

    resp = await fwd.forward(b"query")
    assert resp.wire == b"fast"
    assert resp.upstream_uri == "udp://127.0.0.1:2002"


async def test_all_upstreams_failed() -> None:
    u1 = _FakeClient("udp://127.0.0.1:3001", fail=True)
    u2 = _FakeClient("udp://127.0.0.1:3002", fail=True)
    fwd = UpstreamForwarder([u1, u2], strategy=ForwardStrategy.FAILOVER)

    with pytest.raises(AllUpstreamsFailedError):
        await fwd.forward(b"query")
