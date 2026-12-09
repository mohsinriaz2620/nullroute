"""Unit tests for domain filtering engine, parsers, suffix-walk, trie, and regex safety."""

from pathlib import Path

import pytest

from nullroute.filtering import (
    FilterEngine,
    ReversedLabelTrie,
    SuffixSet,
    UnsafeRegexError,
    build_snapshot,
    normalize_domain,
    parse_adblock,
    parse_hosts,
)


def test_normalize_domain() -> None:
    assert normalize_domain("  WWW.Example.COM. ") == "www.example.com"
    assert normalize_domain("*.ads.example.com") == "ads.example.com"
    assert normalize_domain("") is None
    assert normalize_domain(".") is None


def test_suffix_set_and_trie_equivalence() -> None:
    rules = ["ads.example.com", "tracker.net"]
    suffix = SuffixSet(rules)
    trie = ReversedLabelTrie(rules)

    for q, expected in [
        ("ads.example.com", "ads.example.com"),
        ("sub.ads.example.com", "ads.example.com"),
        ("a.b.tracker.net", "tracker.net"),
        ("example.com", None),
        ("badads.example.com", None),
    ]:
        assert suffix.match(q) == expected
        assert trie.match(q) == expected


def test_filter_precedence_allow_overrides_deny() -> None:
    snap = build_snapshot(
        allow_exact={"good.ads.example.com"},
        allow_suffix={"safe.tracker.net"},
        deny_exact={"exact.bad.test"},
        deny_suffix={"ads.example.com", "tracker.net"},
        regex_patterns=[r"^pixel-[0-9]+\.example\.org$"],
    )
    engine = FilterEngine(snap)

    v1 = engine.check("good.ads.example.com")
    assert v1.blocked is False
    assert v1.allowlisted is True
    assert v1.stage == "allow_exact"

    v2 = engine.check("api.safe.tracker.net")
    assert v2.blocked is False
    assert v2.allowlisted is True
    assert v2.stage == "allow_suffix"

    v3 = engine.check("sub.ads.example.com")
    assert v3.blocked is True
    assert v3.stage == "deny_suffix"
    assert v3.matched_rule == "ads.example.com"

    v4 = engine.check("pixel-42.example.org")
    assert v4.blocked is True
    assert v4.stage == "regex"


def test_parsers(fixtures_dir: Path) -> None:
    hosts_lines = (fixtures_dir / "sample_blocklist_hosts.txt").read_text().splitlines()
    parsed = list(parse_hosts(hosts_lines))
    assert "tracker.adnetwork.test" in parsed
    assert "ads.example.net" in parsed
    assert "localhost" not in parsed

    adblock_lines = [
        "! comment",
        "[Adblock Plus 2.0]",
        "||ad.doubleclick.net^$important",
        "@@||partner.ad.doubleclick.net^",
        "example.com##.banner",
        "||example.com/ads/js^",
    ]
    rules = list(parse_adblock(adblock_lines))
    assert rules == [
        ("ad.doubleclick.net", False),
        ("partner.ad.doubleclick.net", True),
    ]


def test_redos_regex_rejected() -> None:
    with pytest.raises(UnsafeRegexError):
        build_snapshot(regex_patterns=[r"(a+)+$"])
