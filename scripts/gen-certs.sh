#!/usr/bin/env bash
set -euo pipefail

OUT_DIR="${1:-data/certs}"
mkdir -p "$OUT_DIR"

openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout "$OUT_DIR/server.key" \
  -out "$OUT_DIR/server.crt" \
  -days 365 \
  -subj "/CN=nullroute.local" \
  -addext "subjectAltName=DNS:localhost,DNS:nullroute.local,IP:127.0.0.1"

chmod 600 "$OUT_DIR/server.key"
echo "Generated self-signed lab certificate in $OUT_DIR"
