#!/usr/bin/env bash
set -euo pipefail

INSTALL_DIR="${1:-/opt/nullroute}"

if ! id -u nullroute >/dev/null 2>&1; then
  sudo useradd --system --create-home --shell /usr/sbin/nologin nullroute
fi

sudo mkdir -p "$INSTALL_DIR" /etc/nullroute
sudo cp -r . "$INSTALL_DIR"
sudo chown -R nullroute:nullroute "$INSTALL_DIR"

sudo -u nullroute python3.12 -m venv "$INSTALL_DIR/.venv"
sudo -u nullroute "$INSTALL_DIR/.venv/bin/pip" install --upgrade pip
sudo -u nullroute "$INSTALL_DIR/.venv/bin/pip" install -e "$INSTALL_DIR[uvloop]"

sudo cp "$INSTALL_DIR/configs/nullroute.yaml" /etc/nullroute/nullroute.yaml
sudo cp "$INSTALL_DIR/deploy/systemd/nullroute.service" /etc/systemd/system/nullroute.service
sudo systemctl daemon-reload
echo "Installed NullRoute into $INSTALL_DIR. Run: sudo systemctl enable --now nullroute"
