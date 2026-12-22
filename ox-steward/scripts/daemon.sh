#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
mkdir -p logs .run data

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi
# shellcheck disable=SC1091
source .venv/bin/activate

HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8765}"

if ! curl -sf "http://$HOST:$PORT/health" >/dev/null; then
  nohup env PYTHONPATH="$ROOT" python -m uvicorn backend.main:app --host "$HOST" --port "$PORT" >> logs/ox-steward.log 2>&1 </dev/null &
  echo $! > .run/backend.pid
  for _ in $(seq 1 40); do
    curl -sf "http://$HOST:$PORT/health" >/dev/null && break
    sleep 0.25
  done
fi

cd "$ROOT/overlay"
exec env PORT="$PORT" node_modules/electron/dist/Electron.app/Contents/MacOS/Electron .
