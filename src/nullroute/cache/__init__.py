"""DNS response cache package."""

from nullroute.cache.entry import CacheEntry
from nullroute.cache.lru import CacheKey, DnsCache
from nullroute.cache.negative import extract_negative_ttl
from nullroute.cache.optimistic import OptimisticRefresher

__all__ = [
    "CacheEntry",
    "CacheKey",
    "DnsCache",
    "OptimisticRefresher",
    "extract_negative_ttl",
]
