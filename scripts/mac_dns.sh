#!/usr/bin/env bash
# Point this Mac (and so Chrome) at NullRoute, or put the old DNS back.
# Usage: scripts/mac_dns.sh on | off | status
set -euo pipefail
cd "$(dirname "$0")/.."
SAVED=data/mac_dns.saved

iface="$(route -n get default 2>/dev/null | awk '/interface:/{print $2}')"
service="$(networksetup -listnetworkserviceorder | grep -B1 "Device: ${iface:-none})" | head -1 | sed -E 's/^\([0-9*]+\) //')"

flush() { dscacheutil -flushcache || true; }

case "${1:-status}" in
  on)
    [[ -n "$service" ]] || { echo "No active network found." >&2; exit 1; }
    dig +time=2 +tries=1 @127.0.0.1 example.com >/dev/null || { echo "NullRoute is not answering. Run 'make demo' first." >&2; exit 1; }
    mkdir -p data
    if [[ ! -f "$SAVED" ]]; then
      current="$(networksetup -getdnsservers "$service")"
      [[ "$current" =~ ^[0-9a-fA-F.:[:space:]]+$ ]] || current=empty
      { echo "$service"; echo "$current"; } > "$SAVED"
    fi
    networksetup -setdnsservers "$service" 127.0.0.1
    flush
    echo "ON: '$service' now uses NullRoute. Run '$0 off' before you stop it."
    ;;
  off)
    [[ -f "$SAVED" ]] || { echo "Nothing to restore."; exit 0; }
    service="$(head -1 "$SAVED")"
    # shellcheck disable=SC2046
    networksetup -setdnsservers "$service" $(tail -n +2 "$SAVED")
    rm -f "$SAVED"
    flush
    echo "OFF: '$service' is back to its previous DNS."
    ;;
  status)
    echo "Network: ${service:-none}"
    [[ -z "$service" ]] || networksetup -getdnsservers "$service"
    ;;
  *) echo "Usage: $0 on | off | status" >&2; exit 1 ;;
esac
