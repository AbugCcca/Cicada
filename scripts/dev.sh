#!/usr/bin/env bash
set -euo pipefail
APP_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CICADA_PYTHON="${CICADA_PYTHON:-$APP_ROOT/backend/.venv/bin/python}"
if [[ ! -x "$CICADA_PYTHON" ]]; then
  echo "Missing backend/.venv. Install dependencies using README.md first." >&2
  exit 1
fi
if [[ ! -f "$APP_ROOT/frontend/node_modules/next/dist/bin/next" ]]; then
  echo "Missing frontend dependencies. Run npm ci in frontend first." >&2
  exit 1
fi
exec "$CICADA_PYTHON" "$APP_ROOT/scripts/dev.py"

