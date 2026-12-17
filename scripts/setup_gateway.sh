#!/usr/bin/env bash
# Turn a Linux box with NullRoute installed (scripts/install.sh) into a filtering gateway.
# Usage: sudo scripts/setup_gateway.sh <LAN_IF> <WAN_IF>    e.g. eth1 eth0
#        sudo scripts/setup_gateway.sh --remove
set -euo pipefail
cd "$(dirname "$0")/.."

RULES=/etc/nullroute/gateway.nft
SYSCTL=/etc/sysctl.d/90-nullroute-gateway.conf
DROPIN=/etc/systemd/system/nullroute.service.d/gateway.conf

[[ "$(uname)" == Linux ]] || { echo "Gateway mode needs Linux (nftables)." >&2; exit 1; }
[[ $EUID -eq 0 ]] || { echo "Run with sudo." >&2; exit 1; }

if [[ "${1:-}" == --remove ]]; then
  nft delete table inet nullroute_gw 2>/dev/null || true
  rm -f "$RULES" "$SYSCTL" "$DROPIN"
  systemctl daemon-reload
  systemctl restart nullroute
  echo "Gateway rules removed. IP forwarding stays on until reboot."
  exit 0
fi

[[ $# -eq 2 ]] || { echo "Usage: $0 <LAN_IF> <WAN_IF> | --remove" >&2; exit 1; }
for nic in "$1" "$2"; do
  [[ "$nic" =~ ^[A-Za-z0-9_.-]+$ ]] && ip link show "$nic" >/dev/null || { echo "No such interface: $nic" >&2; exit 1; }
done
command -v nft >/dev/null || { echo "Install nftables first." >&2; exit 1; }

mkdir -p /etc/nullroute "$(dirname "$DROPIN")"
sed -e "s/@LAN_IF@/$1/" -e "s/@WAN_IF@/$2/" deploy/firewall/nftables-gateway.conf > "$RULES"
nft -c -f "$RULES"

printf 'net.ipv4.ip_forward=1\nnet.ipv6.conf.all.forwarding=1\n' > "$SYSCTL"
sysctl -q -p "$SYSCTL"

# Load rules before NullRoute starts and let it update the blocked-device sets.
cat > "$DROPIN" <<UNIT
[Service]
Environment=NULLROUTE_GATEWAY__ENABLED=true
ExecStartPre=+$(command -v nft) -f $RULES
AmbientCapabilities=CAP_NET_BIND_SERVICE CAP_NET_ADMIN
CapabilityBoundingSet=CAP_NET_BIND_SERVICE CAP_NET_ADMIN
UNIT
systemctl daemon-reload
systemctl restart nullroute
echo "Gateway active: $1 (LAN) -> NullRoute -> $2 (WAN)."
echo "Devices still need addresses: see deploy/firewall/dnsmasq-dhcp.conf."
