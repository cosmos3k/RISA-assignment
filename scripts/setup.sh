#!/usr/bin/env bash
# One-time setup without launching the server: venv + deps + frontend deps/build + database init.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
python3 -m venv .venv
.venv/bin/pip install -q -r backend/requirements.txt
(cd frontend && npm install --silent && npm run build --silent)
.venv/bin/python scripts/import_data.py
.venv/bin/python scripts/seed_demo.py
echo "Setup complete. Run ./start.sh"
