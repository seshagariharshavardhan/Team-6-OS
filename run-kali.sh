#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
if ! command -v python3 >/dev/null 2>&1; then echo "Python 3 is required."; exit 1; fi
if ! command -v npm >/dev/null 2>&1; then echo "Node.js and npm are required. Install with: sudo apt install nodejs npm"; exit 1; fi
if [ ! -d backend/venv ]; then python3 -m venv backend/venv; fi
source backend/venv/bin/activate
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
if [ ! -d frontend/node_modules ]; then (cd frontend && npm install); fi
cleanup(){ kill "${BACKEND_PID:-}" "${FRONTEND_PID:-}" 2>/dev/null || true; }
trap cleanup EXIT INT TERM
(cd backend && source venv/bin/activate && python app.py) &
BACKEND_PID=$!
(cd frontend && npm run dev) &
FRONTEND_PID=$!
echo "Backend:  http://127.0.0.1:5000"
echo "Frontend: http://127.0.0.1:5173"
echo "Press Ctrl+C to stop both servers."
wait
