"""Compiled regex matcher with ReDoS safety validation."""

from __future__ import annotations

import re
import time
from collections.abc import Iterable

MAX_REGEX_LEN = 256
MAX_REGEX_RULES = 500
_REDOS_PROBE_STRINGS = (
    "a" * 28 + "!",
    "ab" * 14 + "!",
    "tracker." * 8 + "example.com!",
)
# Heuristic rejection of nested quantifiers like (a+)+, (.*)*, ([a-z]+)*
_NESTED_QUANTIFIER_RE = re.compile(r"\([^)]*[+*][^)]*\)[+*{]")


class UnsafeRegexError(ValueError):
    """Raised when a user regex violates length, count, syntax, or ReDoS safety checks."""


def validate_regex(pattern: str) -> re.Pattern[str]:
    """Compile and validate a user regex against ReDoS and length bounds."""
    if not pattern or len(pattern) > MAX_REGEX_LEN:
        raise UnsafeRegexError(f"Regex length must be 1..{MAX_REGEX_LEN} chars")
    if _NESTED_QUANTIFIER_RE.search(pattern):
        raise UnsafeRegexError("Nested quantifiers are rejected to prevent ReDoS")
    try:
        compiled = re.compile(pattern, re.IGNORECASE)
    except re.error as exc:
        raise UnsafeRegexError(f"Invalid regex syntax: {exc}") from exc

    start = time.perf_counter()
    for probe in _REDOS_PROBE_STRINGS:
        compiled.search(probe)
        if time.perf_counter() - start > 0.02:
            raise UnsafeRegexError("Regex exceeded safety evaluation time budget")
    return compiled


class RegexSet:
    """Ordered collection of validated compiled regex rules."""

    __slots__ = ("_patterns",)

    def __init__(self, patterns: Iterable[str] = ()) -> None:
        compiled: list[tuple[str, re.Pattern[str]]] = []
        for raw in patterns:
            if len(compiled) >= MAX_REGEX_RULES:
                raise UnsafeRegexError(f"Regex rule count exceeds {MAX_REGEX_RULES}")
            compiled.append((raw, validate_regex(raw)))
        self._patterns: tuple[tuple[str, re.Pattern[str]], ...] = tuple(compiled)

    def match(self, qname: str) -> str | None:
        for raw, pattern in self._patterns:
            if pattern.search(qname) is not None:
                return raw
        return None

    def __len__(self) -> int:
        return len(self._patterns)
