#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
mkdir -p logs .run

stop_pid() {
  local file="$1"
  if [[ -f "$file" ]]; then
    local pid
    pid="$(cat "$file")"
    if kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
      sleep 0.3
      kill -9 "$pid" 2>/dev/null || true
      echo "[ox-steward] 已停止 pid=$pid ($file)"
    fi
    rm -f "$file"
  fi
}

if [[ "${1:-}" == "docker" ]] || docker compose ps --status running 2>/dev/null | grep -q ox; then
  docker compose down >/dev/null 2>&1 || true
fi

if [[ "$(uname -s)" == "Darwin" ]]; then
  launchctl bootout "gui/$(id -u)/com.expe.ox-steward" >/dev/null 2>&1 || true
fi

stop_pid .run/overlay.pid
stop_pid .run/backend.pid
pkill -f "ox-steward/overlay/node_modules/electron/dist/Electron.app" 2>/dev/null || true
if [[ "$(uname -s)" == "Darwin" ]]; then
  osascript -e 'quit app "桌面小牛"' >/dev/null 2>&1 || true
  pkill -f "桌面小牛.app/Contents/MacOS" >/dev/null 2>&1 || true
fi

# 清 8765，防止僵尸 uvicorn / 旧版 ox-backend
if lsof -ti tcp:8765 >/dev/null 2>&1; then
  lsof -ti tcp:8765 | xargs kill -9 2>/dev/null || true
  echo "[ox-steward] 已释放端口 8765"
fi
