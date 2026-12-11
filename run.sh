#!/usr/bin/env bash
# Start QuickCompare on http://localhost:8000 (needs Python 3.11+)
set -e
cd "$(dirname "$0")/backend"
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
echo "Open http://localhost:8000"
exec .venv/bin/python -m uvicorn app.main:app --port 8000
