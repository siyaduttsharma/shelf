#!/usr/bin/env bash
# Render build: install backend, build the React app into backend/static, seed SQLite.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"

echo "==> Backend dependencies"
pip install --upgrade pip
pip install -r "$ROOT/backend/requirements.txt"

echo "==> Frontend build"
cd "$ROOT/frontend"
npm ci --no-audit --no-fund
npm run build
rm -rf "$ROOT/backend/static"
cp -r dist "$ROOT/backend/static"

echo "==> Seed SQLite (cover art lookup is best-effort)"
cd "$ROOT/backend"
python -m scripts.seed_data --resolve-covers || python -m scripts.seed_data
echo "==> Build complete"
