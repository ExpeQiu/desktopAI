#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
mkdir -p logs .run data

if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "[ox-steward] 已从 .env.example 复制 .env"
fi
set -a
# shellcheck disable=SC1091
_OX_OVERLAY="${OX_OVERLAY-}"
_OX_HEADLESS="${OX_HEADLESS-}"
_AI_MOCK_MODE="${AI_MOCK_MODE-}"
_STEWARD_BACKEND="${STEWARD_BACKEND-}"
_QUOTE_SOURCE="${QUOTE_SOURCE-}"
_JOURNAL_VAULT_DIR="${JOURNAL_VAULT_DIR-}"
_JOURNAL_FALLBACK_DIR="${JOURNAL_FALLBACK_DIR-}"
_OX_STORE="${OX_STORE-}"
source .env
set +a
if [[ -n "$_OX_OVERLAY" ]]; then OX_OVERLAY="$_OX_OVERLAY"; fi
if [[ -n "$_OX_HEADLESS" ]]; then OX_HEADLESS="$_OX_HEADLESS"; fi
if [[ -n "$_AI_MOCK_MODE" ]]; then export AI_MOCK_MODE="$_AI_MOCK_MODE"; fi
if [[ -n "$_STEWARD_BACKEND" ]]; then export STEWARD_BACKEND="$_STEWARD_BACKEND"; fi
if [[ -n "$_QUOTE_SOURCE" ]]; then export QUOTE_SOURCE="$_QUOTE_SOURCE"; fi
if [[ -n "$_JOURNAL_VAULT_DIR" ]]; then export JOURNAL_VAULT_DIR="$_JOURNAL_VAULT_DIR"; fi
if [[ -n "$_JOURNAL_FALLBACK_DIR" ]]; then export JOURNAL_FALLBACK_DIR="$_JOURNAL_FALLBACK_DIR"; fi
if [[ -n "$_OX_STORE" ]]; then export OX_STORE="$_OX_STORE"; fi
if [[ -z "${OPENCLAW_GATEWAY_TOKEN:-}" && -f "$HOME/.openclaw/.env" ]]; then
  OPENCLAW_GATEWAY_TOKEN="$(grep -E '^OPENCLAW_GATEWAY_TOKEN=' "$HOME/.openclaw/.env" | tail -1 | cut -d= -f2- | tr -d "\"'")"
  export OPENCLAW_GATEWAY_TOKEN
fi

if [[ ! -d .venv ]]; then
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -q -r requirements.txt

MODE="${1:-local}"
echo "[ox-steward] start mode=$MODE backend=${STEWARD_BACKEND:-mock} mock=${AI_MOCK_MODE:-true}" | tee -a logs/ox-steward.log

if [[ "$MODE" == "docker" ]]; then
  docker compose up -d
  echo "[ox-steward] docker 已启动"
  exit 0
fi

HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8765}"

if curl -sf "http://$HOST:$PORT/health" >/dev/null; then
  echo "[ox-steward] 后端已在运行 http://$HOST:$PORT/health"
else
  mkdir -p .run
  "$ROOT/.venv/bin/python" - "$ROOT" "$HOST" "$PORT" <<'PY'
import os, subprocess, sys
from pathlib import Path
root, host, port = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
(root / "logs").mkdir(exist_ok=True)
(root / ".run").mkdir(exist_ok=True)
log = open(root / "logs" / "ox-steward.log", "a", encoding="utf-8")
env = os.environ.copy()
env["PYTHONPATH"] = str(root)
proc = subprocess.Popen(
    [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", host, "--port", port],
    cwd=str(root),
    env=env,
    stdout=log,
    stderr=subprocess.STDOUT,
    start_new_session=True,
)
(root / ".run" / "backend.pid").write_text(str(proc.pid), encoding="utf-8")
print(proc.pid)
PY
fi

for i in $(seq 1 40); do
  if curl -sf "http://$HOST:$PORT/health" >/dev/null; then
    echo "[ox-steward] 后端就绪 http://$HOST:$PORT/health"
    break
  fi
  if [[ "$i" -eq 40 ]]; then
    echo "[ox-steward] 后端启动超时，见 logs/ox-steward.log" >&2
    exit 1
  fi
  sleep 0.25
done

if [[ "${OX_OVERLAY:-1}" == "1" && "${OX_HEADLESS:-0}" != "1" ]]; then
  cd "$ROOT/overlay"
  if [[ ! -x node_modules/electron/dist/Electron.app/Contents/MacOS/Electron ]]; then
    ELECTRON_MIRROR="${ELECTRON_MIRROR:-https://npmmirror.com/mirrors/electron/}" npm install --no-fund --no-audit
  fi
  chmod +x "$ROOT/scripts/daemon.sh"
  launchctl bootout "gui/$(id -u)/com.expe.ox-steward" >/dev/null 2>&1 || true
  : > "$ROOT/logs/ox-overlay.log"
  # 用 LaunchServices 拉起，避免随终端退出；默认停在屏幕上
  /usr/bin/open -n "$ROOT/overlay/node_modules/electron/dist/Electron.app" --args "$ROOT/overlay"
  sleep 0.8
  overlay_pid="$(pgrep -n -f "ox-steward/overlay/node_modules/electron/dist/Electron.app/Contents/MacOS/Electron" || true)"
  if [[ -n "$overlay_pid" ]]; then
    echo "$overlay_pid" > "$ROOT/.run/overlay.pid"
    echo "[ox-steward] 已停在桌面上 pid=$overlay_pid"
  else
    echo "[ox-steward] 悬浮层启动失败，见 logs/ox-overlay.log" >&2
    exit 1
  fi
fi
