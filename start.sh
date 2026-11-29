#!/usr/bin/env bash
# SponsorOS — single startup script. Creates a project-local Python venv, installs dependencies,
# builds the frontend (if needed), imports/seeds the database (idempotent, never resets your data) and launches the app.
# Usage: ./start.sh            -> http://localhost:8000
#        ./start.sh --dev      -> API on :8000 + Vite dev server on :5173 (hot reload)
#        ./start.sh --rebuild  -> force a frontend rebuild
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
PORT="${PORT:-8000}"

# Optional: point at a Node install that is not on PATH, e.g. NODE_BIN_DIR=/opt/node/bin ./start.sh
[ -n "${NODE_BIN_DIR:-}" ] && export PATH="$NODE_BIN_DIR:$PATH"

PY="${PYTHON:-python3}"
command -v "$PY" >/dev/null || { echo "Python 3.10+ is required (python3 not found)."; exit 1; }
if [ ! -d .venv ]; then echo "→ Creating virtualenv (.venv)"; "$PY" -m venv .venv; fi
REQ_HASH=$(shasum backend/requirements.txt | cut -d' ' -f1)
if [ ! -f .venv/.req_hash ] || [ "$(cat .venv/.req_hash)" != "$REQ_HASH" ]; then
  echo "→ Installing Python dependencies"; .venv/bin/pip install -q --upgrade pip >/dev/null 2>&1 || true
  .venv/bin/pip install -q -r backend/requirements.txt && echo "$REQ_HASH" > .venv/.req_hash
fi

NEED_BUILD=0
[ "${1:-}" = "--rebuild" ] && NEED_BUILD=1
[ ! -f frontend/dist/index.html ] && NEED_BUILD=1
if [ "${1:-}" = "--dev" ] || [ "$NEED_BUILD" = "1" ]; then
  command -v node >/dev/null && command -v npm >/dev/null || { echo "Node.js 18+ and npm are required to build the frontend (https://nodejs.org). Set NODE_BIN_DIR if it is not on PATH."; exit 1; }
  [ -d frontend/node_modules ] || { echo "→ Installing frontend dependencies"; (cd frontend && npm install --silent); }
fi
if [ "$NEED_BUILD" = "1" ] && [ "${1:-}" != "--dev" ]; then echo "→ Building frontend"; (cd frontend && npm run build --silent); fi

echo "→ Initialising database (idempotent)"
.venv/bin/python scripts/import_data.py >/dev/null
.venv/bin/python scripts/seed_demo.py >/dev/null

if [ "${1:-}" = "--dev" ]; then
  echo "→ Dev mode: API http://localhost:$PORT  UI http://localhost:5173"
  .venv/bin/python -m uvicorn backend.app.main:app --port "$PORT" --reload &
  API=$!; trap 'kill $API 2>/dev/null' EXIT
  (cd frontend && npm run dev -- --host 127.0.0.1)
else
  echo "→ SponsorOS running at http://localhost:$PORT   (Ctrl+C to stop)"
  exec .venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port "$PORT"
fi
