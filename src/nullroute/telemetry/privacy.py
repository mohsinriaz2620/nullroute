"""Telemetry client IP privacy masking levels."""

from __future__ import annotations

import ipaddress
from enum import StrEnum


class PrivacyLevel(StrEnum):
    FULL = "full"
    ANONYMIZED = "anonymized"
    COUNTERS = "counters"


def mask_client_ip(ip: str, level: PrivacyLevel | str) -> str:
    """Mask client IP according to the configured privacy level."""
    lvl = PrivacyLevel(level)
    if lvl == PrivacyLevel.FULL:
        return ip
    if lvl == PrivacyLevel.COUNTERS:
        return "0.0.0.0"

    # ANONYMIZED: /24 for IPv4, /48 for IPv6
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return "0.0.0.0"

    if addr.version == 4:
        net = ipaddress.ip_network(f"{addr}/24", strict=False)
        return str(net.network_address)
    net6 = ipaddress.ip_network(f"{addr}/48", strict=False)
    return str(net6.network_address)
