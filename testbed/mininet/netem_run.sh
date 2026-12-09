#!/usr/bin/env bash
set -euo pipefail

IFACE="${1:-s1-eth4}"
DELAY="${2:-100ms}"
JITTER="${3:-20ms}"
LOSS="${4:-2%}"
DEADMAN_SECONDS="${5:-300}"

echo "Scheduling netem deadman reset on $IFACE in ${DEADMAN_SECONDS}s..."
(sleep "$DEADMAN_SECONDS" && tc qdisc del dev "$IFACE" root 2>/dev/null && echo "Deadman reset executed on $IFACE") &

tc qdisc replace dev "$IFACE" root netem delay "$DELAY" "$JITTER" loss "$LOSS"
echo "Applied tc netem on $IFACE: delay=$DELAY jitter=$JITTER loss=$LOSS"
