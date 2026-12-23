#!/usr/bin/env bash
# launchd 守护入口：后端不在就拉起，然后前台跑 Electron，退出后由 KeepAlive 再拉起。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
mkdir -p logs .run data

HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8768}"
PYTHON="${PYTHON:-$ROOT/.venv/bin/python}"
ELECTRON="$ROOT/node_modules/electron/dist/Electron.app/Contents/MacOS/Electron"
LOG="$ROOT/logs/desktop-ticker.log"

health() {
  curl -sf "http://$HOST:$PORT/health" >/dev/null
}

if [[ ! -x "$PYTHON" ]]; then
  echo "[DesktopTicker] 未找到 $PYTHON" | tee -a "$LOG" >&2
  exit 1
fi
if [[ ! -x "$ELECTRON" ]]; then
  echo "[DesktopTicker] 未找到 Electron，请先 npm install" | tee -a "$LOG" >&2
  exit 1
fi

if ! health; then
  "$PYTHON" - "$ROOT" "$HOST" "$PORT" "$PYTHON" <<'PY'
import os, subprocess, sys
from pathlib import Path
root, host, port, python = Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
(root / "logs").mkdir(exist_ok=True)
(root / ".run").mkdir(exist_ok=True)
log = open(root / "logs" / "desktop-ticker.log", "a", encoding="utf-8")
env = os.environ.copy()
env["PYTHONPATH"] = str(root)
env["OX_STORE"] = env.get("OX_STORE") or "sqlite"
proc = subprocess.Popen(
    [python, "-m", "uvicorn", "backend.main:app", "--host", host, "--port", port],
    cwd=str(root),
    env=env,
    stdout=log,
    stderr=subprocess.STDOUT,
    start_new_session=True,
)
(root / ".run" / "backend.pid").write_text(str(proc.pid), encoding="utf-8")
print(proc.pid)
PY
  for _ in $(seq 1 40); do
    health && break
    sleep 0.25
  done
  if ! health; then
    echo "[DesktopTicker] 后端启动超时，见 logs/desktop-ticker.log" | tee -a "$LOG" >&2
    exit 1
  fi
fi

echo "[DesktopTicker] watch 启动 PORT=$PORT" >> "$LOG"
exec env PORT="$PORT" PYTHON="$PYTHON" "$ELECTRON" "$ROOT"
