"""Domain filtering engine, matchers, parsers, and snapshot loader."""

from nullroute.filtering.engine import FilterEngine, FilterVerdict, build_snapshot
from nullroute.filtering.exactset import ExactSet
from nullroute.filtering.loader import (
    BlocklistLoader,
    BlocklistSource,
    ListSyncResult,
    UserRulesBundle,
)
from nullroute.filtering.normalize import normalize_domain
from nullroute.filtering.parser_adblock import parse_adblock
from nullroute.filtering.parser_hosts import parse_hosts
from nullroute.filtering.regexset import (
    MAX_REGEX_LEN,
    MAX_REGEX_RULES,
    RegexSet,
    UnsafeRegexError,
    validate_regex,
)
from nullroute.filtering.snapshot import FilterSnapshot, SnapshotCounts
from nullroute.filtering.suffixset import SuffixSet
from nullroute.filtering.trie import ReversedLabelTrie

__all__ = [
    "BlocklistLoader",
    "BlocklistSource",
    "ExactSet",
    "FilterEngine",
    "FilterSnapshot",
    "FilterVerdict",
    "ListSyncResult",
    "MAX_REGEX_LEN",
    "MAX_REGEX_RULES",
    "RegexSet",
    "ReversedLabelTrie",
    "SnapshotCounts",
    "SuffixSet",
    "UnsafeRegexError",
    "UserRulesBundle",
    "build_snapshot",
    "normalize_domain",
    "parse_adblock",
    "parse_hosts",
    "validate_regex",
]
