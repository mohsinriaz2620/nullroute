#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../frontend"
npm ci || npm install
npm run build
echo "Built React SPA into src/nullroute/web/static"
