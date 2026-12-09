"""Unit tests for CNAME uncloaking inspector."""

import json
from pathlib import Path

from nullroute.cname import inspect_cnames
from nullroute.dnswire import (
    ARecord,
    Header,
    Message,
    NameRecord,
    Question,
    ResourceRecord,
    RRClass,
    RRType,
)
from nullroute.filtering import FilterEngine, build_snapshot


def test_cname_cloaked_fixture_blocked(fixtures_dir: Path) -> None:
    fixture = json.loads((fixtures_dir / "cname_cloaked.json").read_text())
    engine = FilterEngine(build_snapshot(deny_suffix={fixture["blocked_target"]}))

    qname = fixture["query"]["qname"]
    chain = fixture["cname_chain"]
    msg = Message(
        header=Header.build(id=1, qr=1, qdcount=1, ancount=3),
        questions=[Question(qname, RRType.A)],
        answers=[
            ResourceRecord(chain[0], RRType.CNAME, RRClass.IN, 120, NameRecord(chain[1])),
            ResourceRecord(chain[1], RRType.CNAME, RRClass.IN, 120, NameRecord(chain[2])),
            ResourceRecord(chain[2], RRType.A, RRClass.IN, 60, ARecord(fixture["final_ip"])),
        ],
    )

    res = inspect_cnames(msg, engine, allowlisted=False)
    assert res.blocked is True
    assert res.matched_rule == fixture["blocked_target"]
    assert res.cname_chain == chain[1:]


def test_cname_allowlist_provenance_skips_blocking() -> None:
    engine = FilterEngine(build_snapshot(deny_suffix={"tracker.adnetwork.test"}))
    msg = Message(
        header=Header.build(id=2, qr=1, qdcount=1, ancount=1),
        questions=[Question("trusted.shop.example", RRType.A)],
        answers=[
            ResourceRecord(
                "trusted.shop.example",
                RRType.CNAME,
                RRClass.IN,
                120,
                NameRecord("tracker.adnetwork.test"),
            )
        ],
    )

    res = inspect_cnames(msg, engine, allowlisted=True)
    assert res.blocked is False
    assert res.cname_chain == ["tracker.adnetwork.test"]
