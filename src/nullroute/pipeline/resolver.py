"""Unified DNS resolution pipeline orchestrating all filtering, caching, and upstream stages."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Protocol

from nullroute.cache import DnsCache, OptimisticRefresher, extract_negative_ttl
from nullroute.cname import inspect_cnames
from nullroute.dnswire import (
    Header,
    Message,
    Question,
    Rcode,
    RRClass,
    RRType,
    WireError,
    make_formerr_reply,
    min_ttl,
    peek_question,
)
from nullroute.filtering import FilterEngine, FilterVerdict
from nullroute.pipeline.decision import Action, Decision
from nullroute.profiles import ProfileMatcher
from nullroute.sinkhole import BlockingMode, synthesize_blocked_reply
from nullroute.transport.clientinfo import ClientInfo
from nullroute.upstream import AllUpstreamsFailedError, UpstreamForwarder

logger = logging.getLogger(__name__)

# Answering NXDOMAIN tells Firefox and iCloud Private Relay to use this network's DNS.
CANARY_DOMAINS = frozenset(
    {"use-application-dns.net", "mask.icloud.com", "mask-h2.icloud.com"}
)


class TelemetrySink(Protocol):
    def record_decision(self, decision: Decision) -> None: ...


@dataclass(slots=True)
class PipelineSettings:
    blocking_mode: str = BlockingMode.NULL
    blocked_ttl: int = 300
    custom_ipv4: str = "0.0.0.0"
    custom_ipv6: str = "::"
    optimistic_cache: bool = True
    optimistic_ttl: int = 30


class DnsPipeline:
    """The brain: peek/parse -> profile -> pause -> filter -> cache -> upstream -> cname -> cache -> telemetry."""

    def __init__(
        self,
        *,
        filter_engine: FilterEngine,
        cache: DnsCache,
        forwarder: UpstreamForwarder,
        profiles: ProfileMatcher | None = None,
        settings: PipelineSettings | None = None,
        telemetry: TelemetrySink | None = None,
        refresher: OptimisticRefresher | None = None,
    ) -> None:
        self.filter_engine = filter_engine
        self.cache = cache
        self.forwarder = forwarder
        self.profiles = profiles or ProfileMatcher()
        self.settings = settings or PipelineSettings()
        self.telemetry = telemetry
        self.refresher = refresher or OptimisticRefresher()
        self._paused_until: float | None = None

    @property
    def paused_until(self) -> float | None:
        if self._paused_until is not None and time.time() >= self._paused_until:
            self._paused_until = None
        return self._paused_until

    def pause(self, minutes: int) -> float:
        self._paused_until = time.time() + max(1, minutes) * 60
        return self._paused_until

    def resume(self) -> None:
        self._paused_until = None

    def is_globally_paused(self) -> bool:
        return self.paused_until is not None

    async def handle(self, wire: bytes, client: ClientInfo) -> bytes | None:
        decision = await self._execute_wire(wire, client)
        return decision.reply_wire or None

    async def resolve_with_trace(
        self,
        qname: str,
        qtype: int = RRType.A,
        client_ip: str = "127.0.0.1",
        *,
        skip_cache: bool = False,
    ) -> Decision:
        query = Message(
            header=Header.build(id=0x1337, rd=1, qdcount=1),
            questions=[Question(qname=qname, qtype=qtype, qclass=RRClass.IN)],
        )
        client = ClientInfo(ip=client_ip, transport="internal")
        return await self._execute_wire(query.pack(), client, skip_cache=skip_cache, record_telemetry=False)

    async def _execute_wire(
        self,
        wire: bytes,
        client: ClientInfo,
        *,
        skip_cache: bool = False,
        record_telemetry: bool = True,
    ) -> Decision:
        t_start = time.perf_counter()
        timings: dict[str, float] = {}

        # 1. Fast-path parse (Header + first Question)
        t0 = time.perf_counter()
        try:
            header, question = peek_question(wire)
        except WireError as exc:
            timings["parse"] = (time.perf_counter() - t0) * 1000.0
            formerr = make_formerr_reply(wire) or b""
            decision = Decision(
                action=Action.ERROR,
                reason=f"wire_error:{type(exc).__name__}",
                qname="<malformed>",
                qtype=0,
                rcode=Rcode.FORMERR,
                client_ip=client.ip,
                transport=client.transport,
                stage_timings_ms=timings,
                total_ms=(time.perf_counter() - t_start) * 1000.0,
                reply_wire=formerr,
            )
            if record_telemetry and self.telemetry is not None:
                self.telemetry.record_decision(decision)
            return decision
        timings["parse"] = (time.perf_counter() - t0) * 1000.0

        if question is None:
            reply_msg = Message(
                header=Header.build(
                    id=header.id,
                    qr=1,
                    opcode=header.opcode,
                    rd=header.rd,
                    ra=1,
                    rcode=Rcode.FORMERR,
                )
            )
            decision = Decision(
                action=Action.ERROR,
                reason="empty_question",
                qname=".",
                qtype=0,
                rcode=Rcode.FORMERR,
                client_ip=client.ip,
                transport=client.transport,
                stage_timings_ms=timings,
                total_ms=(time.perf_counter() - t_start) * 1000.0,
                reply_wire=reply_msg.pack(),
                reply_message=reply_msg,
            )
            if record_telemetry and self.telemetry is not None:
                self.telemetry.record_decision(decision)
            return decision

        qname = question.qname
        qtype = question.qtype
        qclass = question.qclass

        # 2. Profile & pause check
        t0 = time.perf_counter()
        profile = self.profiles.match(client.ip)
        paused = self.is_globally_paused() or (profile is not None and profile.is_paused())
        blocking_mode = (
            profile.blocking_mode
            if profile is not None and profile.blocking_mode
            else self.settings.blocking_mode
        )
        extra_lists = profile.extra_lists if profile is not None else ()
        timings["profile"] = (time.perf_counter() - t0) * 1000.0

        # 3. Domain filtering (unless paused)
        verdict = FilterVerdict(blocked=False)
        t0 = time.perf_counter()
        if not paused:
            if qname.rstrip(".").lower() in CANARY_DOMAINS:
                blocking_mode = BlockingMode.NXDOMAIN
                verdict = FilterVerdict(blocked=True, stage="canary", matched_rule=qname)
            else:
                device_verdict = profile.policy.check(qname) if profile is not None else None
                verdict = device_verdict or self.filter_engine.check(
                    qname, extra_list_ids=extra_lists
                )
        timings["filter"] = (time.perf_counter() - t0) * 1000.0

        if verdict.blocked:
            t0 = time.perf_counter()
            query_msg = Message.unpack(wire)
            sink_msg = synthesize_blocked_reply(
                query_msg,
                mode=blocking_mode,
                ttl=self.settings.blocked_ttl,
                custom_ipv4=self.settings.custom_ipv4,
                custom_ipv6=self.settings.custom_ipv6,
            )
            reply_wire = sink_msg.pack(compress=True)
            timings["sinkhole"] = (time.perf_counter() - t0) * 1000.0
            decision = Decision(
                action=Action.BLOCKED,
                reason=f"filter:{verdict.stage}",
                qname=qname,
                qtype=qtype,
                rcode=sink_msg.header.rcode,
                client_ip=client.ip,
                transport=client.transport,
                matched_rule=verdict.matched_rule,
                list_id=verdict.list_id,
                stage_timings_ms=timings,
                total_ms=(time.perf_counter() - t_start) * 1000.0,
                reply_wire=reply_wire,
                reply_message=sink_msg,
            )
            if record_telemetry and self.telemetry is not None:
                self.telemetry.record_decision(decision)
            return decision

        # 4. Cache lookup
        cache_key = DnsCache.make_key(qname, qtype, qclass)
        if not skip_cache:
            t0 = time.perf_counter()
            entry, is_stale = self.cache.get(cache_key)
            timings["cache"] = (time.perf_counter() - t0) * 1000.0

            if entry is not None and extra_lists and not paused and not verdict.allowlisted:
                # Cached replies are clean for the global rules only; this device has extra lists.
                cached_msg = Message.unpack(entry.materialize(header.id))
                if inspect_cnames(
                    cached_msg, self.filter_engine, extra_list_ids=extra_lists
                ).blocked:
                    entry = None

            if entry is not None:
                if is_stale and self.settings.optimistic_cache:
                    reply_wire = entry.materialize(
                        header.id, optimistic_ttl=self.settings.optimistic_ttl
                    )
                    self._schedule_refresh(cache_key, wire)
                    action = Action.STALE
                    reason = "cache:optimistic_stale"
                else:
                    reply_wire = entry.materialize(header.id)
                    action = Action.CACHED
                    reason = "cache:hit"

                try:
                    cached_hdr, _ = peek_question(reply_wire)
                    rcode = cached_hdr.rcode
                except WireError:
                    rcode = Rcode.NOERROR

                decision = Decision(
                    action=action,
                    reason=reason,
                    qname=qname,
                    qtype=qtype,
                    rcode=rcode,
                    client_ip=client.ip,
                    transport=client.transport,
                    stage_timings_ms=timings,
                    total_ms=(time.perf_counter() - t_start) * 1000.0,
                    reply_wire=reply_wire,
                )
                if record_telemetry and self.telemetry is not None:
                    self.telemetry.record_decision(decision)
                return decision

        # 5. Upstream forward on cache miss
        t0 = time.perf_counter()
        try:
            up_resp = await self.forwarder.forward(wire)
        except AllUpstreamsFailedError as exc:
            timings["upstream"] = (time.perf_counter() - t0) * 1000.0
            query_msg = Message.unpack(wire)
            servfail = Message.make_response(query_msg, rcode=Rcode.SERVFAIL)
            decision = Decision(
                action=Action.ERROR,
                reason=f"upstream_failed:{exc}",
                qname=qname,
                qtype=qtype,
                rcode=Rcode.SERVFAIL,
                client_ip=client.ip,
                transport=client.transport,
                stage_timings_ms=timings,
                total_ms=(time.perf_counter() - t_start) * 1000.0,
                reply_wire=servfail.pack(),
                reply_message=servfail,
            )
            if record_telemetry and self.telemetry is not None:
                self.telemetry.record_decision(decision)
            return decision
        timings["upstream"] = (time.perf_counter() - t0) * 1000.0

        # Parse upstream reply for CNAME inspection + caching
        try:
            up_msg = Message.unpack(up_resp.wire)
        except WireError as exc:
            query_msg = Message.unpack(wire)
            servfail = Message.make_response(query_msg, rcode=Rcode.SERVFAIL)
            decision = Decision(
                action=Action.ERROR,
                reason=f"upstream_wire_error:{exc}",
                qname=qname,
                qtype=qtype,
                rcode=Rcode.SERVFAIL,
                client_ip=client.ip,
                transport=client.transport,
                upstream=up_resp.upstream_uri,
                stage_timings_ms=timings,
                total_ms=(time.perf_counter() - t_start) * 1000.0,
                reply_wire=servfail.pack(),
                reply_message=servfail,
            )
            if record_telemetry and self.telemetry is not None:
                self.telemetry.record_decision(decision)
            return decision

        # Ensure returned ID matches client query ID
        up_msg.header.id = header.id

        # 6. CNAME uncloaking inspection (Phase 2 filtering)
        t0 = time.perf_counter()
        cname_res = (
            inspect_cnames(
                up_msg,
                self.filter_engine,
                allowlisted=verdict.allowlisted,
                extra_list_ids=extra_lists,
            )
            if not paused
            else inspect_cnames(up_msg, self.filter_engine, allowlisted=True)
        )
        timings["cname"] = (time.perf_counter() - t0) * 1000.0

        if cname_res.blocked:
            query_msg = Message.unpack(wire)
            sink_msg = synthesize_blocked_reply(
                query_msg,
                mode=blocking_mode,
                ttl=self.settings.blocked_ttl,
                custom_ipv4=self.settings.custom_ipv4,
                custom_ipv6=self.settings.custom_ipv6,
            )
            reply_wire = sink_msg.pack(compress=True)
            decision = Decision(
                action=Action.BLOCKED_CNAME,
                reason=f"cname:{cname_res.matched_target}",
                qname=qname,
                qtype=qtype,
                rcode=sink_msg.header.rcode,
                client_ip=client.ip,
                transport=client.transport,
                matched_rule=cname_res.matched_rule,
                list_id=cname_res.list_id,
                cname_chain=cname_res.cname_chain,
                upstream=up_resp.upstream_uri,
                stage_timings_ms=timings,
                total_ms=(time.perf_counter() - t_start) * 1000.0,
                reply_wire=reply_wire,
                reply_message=sink_msg,
            )
            if record_telemetry and self.telemetry is not None:
                self.telemetry.record_decision(decision)
            return decision

        # 7. Store permitted reply in cache
        final_wire = up_msg.pack(compress=True)
        self._cache_if_clean(cache_key, up_msg, final_wire)

        decision = Decision(
            action=Action.ALLOWED,
            reason="allowlisted" if verdict.allowlisted else "upstream",
            qname=qname,
            qtype=qtype,
            rcode=up_msg.header.rcode,
            client_ip=client.ip,
            transport=client.transport,
            matched_rule=verdict.matched_rule if verdict.allowlisted else None,
            cname_chain=cname_res.cname_chain,
            upstream=up_resp.upstream_uri,
            stage_timings_ms=timings,
            total_ms=(time.perf_counter() - t_start) * 1000.0,
            reply_wire=final_wire,
            reply_message=up_msg,
        )
        if record_telemetry and self.telemetry is not None:
            self.telemetry.record_decision(decision)
        return decision

    def _cache_if_clean(
        self, cache_key: tuple[str, int, int], msg: Message, packed: bytes
    ) -> None:
        """Cache a reply only if its CNAME chain passes the global rules.

        The cache is shared, so a reply fetched while paused or for an allowlisted device
        must not be stored where it would skip CNAME inspection for everyone else.
        """
        if inspect_cnames(msg, self.filter_engine).blocked:
            self.cache.delete(cache_key)
            return
        neg_ttl = extract_negative_ttl(msg)
        ttl = neg_ttl if neg_ttl is not None else min_ttl(msg, default=0)
        if ttl > 0:
            self.cache.put(cache_key, packed, ttl, negative=neg_ttl is not None)

    def _schedule_refresh(
        self,
        cache_key: tuple[str, int, int],
        wire: bytes,
    ) -> None:
        async def _refresh() -> None:
            up_resp = await self.forwarder.forward(wire)
            up_msg = Message.unpack(up_resp.wire)
            self._cache_if_clean(cache_key, up_msg, up_msg.pack(compress=True))

        self.refresher.trigger(cache_key, _refresh)
