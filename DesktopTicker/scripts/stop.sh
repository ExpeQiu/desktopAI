#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8768}"

launchctl bootout "gui/$(id -u)/com.expe.desktopticker" >/dev/null 2>&1 || true
"$ROOT/scripts/daemon.sh" stop

pkill -f "$ROOT/node_modules/electron/dist/Electron.app/Contents/MacOS/Electron" >/dev/null 2>&1 || true

if [[ -f "$ROOT/.run/backend.pid" ]]; then
  pid="$(cat "$ROOT/.run/backend.pid")"
  if kill -0 "$pid" 2>/dev/null; then
    kill "$pid" 2>/dev/null || true
    sleep 0.3
    kill -9 "$pid" 2>/dev/null || true
  fi
  rm -f "$ROOT/.run/backend.pid"
fi

if lsof -ti tcp:"$PORT" >/dev/null 2>&1; then
  # 只释放本项目守护占用的端口，避免误伤 8765 / 8766 上的其他服务
  owner="$(lsof -ti tcp:"$PORT" | head -1)"
  if [[ -n "$owner" ]] && ps -p "$owner" -o command= | grep -q "uvicorn backend.main:app"; then
    cwd="$(lsof -p "$owner" | awk '$4=="cwd" {print $NF}')"
    if [[ "$cwd" == "$ROOT" ]]; then
      kill "$owner" 2>/dev/null || true
      echo "[DesktopTicker] 已释放端口 $PORT"
    fi
  fi
fi

echo "[DesktopTicker] 已停止"
