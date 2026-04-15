#!/usr/bin/env bash
set -euo pipefail
mkdir -p data/storage/public/preview data/storage/public/production
mkdir -p data/backups
mkdir -p infra/cloudflared/generated
mkdir -p docs
if [ ! -f infra/cloudflared/generated/config.yml ]; then
  cp infra/cloudflared/config.example.yml infra/cloudflared/generated/config.yml
fi
if [ ! -f .env ]; then
  cp .env.example .env
fi
python scripts/validate_env.py || true
echo "[OK] bootstrap complete"
echo "Next steps:"
echo "  1) fill .env secrets"
echo "  2) docker compose up -d postgres redis"
echo "  3) docker compose --profile ops run --rm migrate"
echo "  4) docker compose up --build"
echo "  5) docker compose --profile ops run --rm diagnostics"
