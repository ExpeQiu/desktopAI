#!/usr/bin/env bash
# 安装 / 卸载 DesktopTicker 守护（LaunchAgent + KeepAlive）
# Lexar 是 exFAT：launchd 能执行其上的 Python/Electron，但不能读/执行 .sh。
# 因此 ProgramArguments、WorkingDirectory、日志必须落在本机盘，由本机 run.sh 再调仓库里的解释器。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PLIST_NAME="com.expe.desktopticker"
PLIST_PATH="$HOME/Library/LaunchAgents/${PLIST_NAME}.plist"
USER_ID="$(id -u)"
SERVICE_TARGET="gui/${USER_ID}"
SERVICE_ID="${SERVICE_TARGET}/${PLIST_NAME}"
HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8768}"
SUPPORT_DIR="$HOME/Library/Application Support/DesktopTicker"
RUN_SH="$SUPPORT_DIR/run.sh"
LOG_DIR="$HOME/Library/Logs/DesktopTicker"
OUT_LOG="$LOG_DIR/daemon.out.log"
ERR_LOG="$LOG_DIR/daemon.err.log"

is_loaded() {
  launchctl print "$SERVICE_ID" >/dev/null 2>&1
}

stop_service() {
  launchctl bootout "$SERVICE_TARGET" "$PLIST_PATH" >/dev/null 2>&1 || true
  launchctl bootout "$SERVICE_ID" >/dev/null 2>&1 || true
}

stop_backend() {
  # uvicorn 以 start_new_session 拉起，bootout 只停 Electron；不杀掉后端的话 restart 仍会沿用旧 schema。
  local pid owner cwd
  if [[ -f "$ROOT/.run/backend.pid" ]]; then
    pid="$(cat "$ROOT/.run/backend.pid")"
    if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
      sleep 0.3
      kill -9 "$pid" 2>/dev/null || true
    fi
    rm -f "$ROOT/.run/backend.pid"
  fi
  if lsof -ti "tcp:$PORT" >/dev/null 2>&1; then
    owner="$(lsof -ti "tcp:$PORT" | head -1)"
    if [[ -n "$owner" ]] && ps -p "$owner" -o command= | grep -q "uvicorn backend.main:app"; then
      cwd="$(lsof -a -p "$owner" -d cwd -Fn | awk '/^n/ { print substr($0, 2); exit }')"
      if [[ "$cwd" == "$ROOT" ]]; then
        kill "$owner" 2>/dev/null || true
        sleep 0.2
        kill -9 "$owner" 2>/dev/null || true
      fi
    fi
  fi
}

write_runner() {
  mkdir -p "$SUPPORT_DIR" "$LOG_DIR" "$ROOT/.run" "$ROOT/logs"
  ROOT="$ROOT" HOST="$HOST" PORT="$PORT" RUN_SH="$RUN_SH" LOG_DIR="$LOG_DIR" /usr/bin/python3 - <<'PY'
import os
from pathlib import Path

root = os.environ["ROOT"]
host = os.environ["HOST"]
port = os.environ["PORT"]
run_sh = Path(os.environ["RUN_SH"])
log_dir = os.environ["LOG_DIR"]
script = f"""#!/bin/bash
set -euo pipefail
ROOT={root!r}
HOST="${{HOST:-{host}}}"
PORT="${{PORT:-{port}}}"
PYTHON="${{PYTHON:-$ROOT/.venv/bin/python}}"
ELECTRON="$ROOT/node_modules/electron/dist/Electron.app/Contents/MacOS/Electron"
LOG_DIR={log_dir!r}
LOG="$LOG_DIR/desktop-ticker.log"
mkdir -p "$LOG_DIR" "$ROOT/logs" "$ROOT/.run" "$ROOT/data"

health() {{
  curl -sf "http://$HOST:$PORT/health" >/dev/null
}}

for _ in $(seq 1 90); do
  if [[ -x "$PYTHON" && -x "$ELECTRON" && -f "$ROOT/backend/main.py" ]]; then
    break
  fi
  sleep 1
done

if [[ ! -x "$PYTHON" ]]; then
  echo "[DesktopTicker] 未找到 $PYTHON" | tee -a "$LOG" >&2
  exit 1
fi
if [[ ! -x "$ELECTRON" ]]; then
  echo "[DesktopTicker] 未找到 Electron，请先 npm install" | tee -a "$LOG" >&2
  exit 1
fi

if ! health; then
  "$PYTHON" - "$ROOT" "$HOST" "$PORT" "$PYTHON" "$LOG" <<'PYINNER'
import os, subprocess, sys
from pathlib import Path
root, host, port, python, log_path = Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]
(root / "logs").mkdir(exist_ok=True)
(root / ".run").mkdir(exist_ok=True)
Path(log_path).parent.mkdir(parents=True, exist_ok=True)
log = open(log_path, "a", encoding="utf-8")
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
PYINNER
  for _ in $(seq 1 40); do
    health && break
    sleep 0.25
  done
  if ! health; then
    echo "[DesktopTicker] 后端启动超时，见 $LOG" | tee -a "$LOG" >&2
    exit 1
  fi
fi

echo "[DesktopTicker] watch 启动 PORT=$PORT" >> "$LOG"
exec env PORT="$PORT" PYTHON="$PYTHON" "$ELECTRON" "$ROOT"
"""
run_sh.write_text(script, encoding="utf-8")
run_sh.chmod(0o755)
PY
  chmod +x "$ROOT/scripts/watch.sh" "$ROOT/scripts/daemon.sh" "$ROOT/scripts/start.sh" "$ROOT/scripts/stop.sh"
}

write_plist() {
  mkdir -p "$HOME/Library/LaunchAgents" "$LOG_DIR"
  write_runner
  cat > "$PLIST_PATH" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>Label</key>
	<string>${PLIST_NAME}</string>
	<key>ProgramArguments</key>
	<array>
		<string>/bin/bash</string>
		<string>${RUN_SH}</string>
	</array>
	<key>WorkingDirectory</key>
	<string>${SUPPORT_DIR}</string>
	<key>RunAtLoad</key>
	<true/>
	<key>KeepAlive</key>
	<true/>
	<key>ThrottleInterval</key>
	<integer>3</integer>
	<key>LimitLoadToSessionType</key>
	<string>Aqua</string>
	<key>ProcessType</key>
	<string>Interactive</string>
	<key>StandardOutPath</key>
	<string>${OUT_LOG}</string>
	<key>StandardErrorPath</key>
	<string>${ERR_LOG}</string>
	<key>EnvironmentVariables</key>
	<dict>
		<key>HOME</key>
		<string>${HOME}</string>
		<key>PATH</key>
		<string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
		<key>LANG</key>
		<string>en_US.UTF-8</string>
		<key>PORT</key>
		<string>${PORT}</string>
		<key>HOST</key>
		<string>${HOST}</string>
		<key>PYTHON</key>
		<string>${ROOT}/.venv/bin/python</string>
		<key>OX_STORE</key>
		<string>sqlite</string>
	</dict>
</dict>
</plist>
EOF
}

load_service() {
  launchctl enable "$SERVICE_ID" >/dev/null 2>&1 || true
  launchctl bootstrap "$SERVICE_TARGET" "$PLIST_PATH"
}

wait_ready() {
  for _ in $(seq 1 80); do
    if curl -sf "http://$HOST:$PORT/health" >/dev/null && pgrep -f "$ROOT/node_modules/electron/dist/Electron.app/Contents/MacOS/Electron" >/dev/null; then
      return 0
    fi
    sleep 0.25
  done
  return 1
}

case "${1:-start}" in
  start|install)
    echo "[DesktopTicker] 启用守护 PORT=$PORT"
    write_plist
    stop_service
    stop_backend
    load_service
    if wait_ready; then
      echo "[DesktopTicker] 守护已运行 http://$HOST:$PORT/health"
      echo "[DesktopTicker] plist: $PLIST_PATH"
      echo "[DesktopTicker] runner: $RUN_SH"
    else
      echo "[DesktopTicker] 守护启动超时，见 $ERR_LOG 与 $LOG_DIR/desktop-ticker.log" >&2
      launchctl print "$SERVICE_ID" 2>/dev/null | sed -n '1,50p' >&2 || true
      exit 1
    fi
    ;;
  stop|uninstall)
    echo "[DesktopTicker] 停止守护"
    stop_service
    stop_backend
    ;;
  restart)
    "$0" stop
    sleep 0.4
    "$0" start
    ;;
  status)
    echo "plist: $PLIST_PATH"
    if [[ -f "$PLIST_PATH" ]]; then echo "plist: 存在"; else echo "plist: 不存在"; fi
    if is_loaded; then echo "launchd: 已加载"; else echo "launchd: 未加载"; exit 1; fi
    if curl -sf "http://$HOST:$PORT/health" >/dev/null; then echo "backend: 就绪"; else echo "backend: 未就绪"; fi
    if pgrep -f "$ROOT/node_modules/electron/dist/Electron.app/Contents/MacOS/Electron" >/dev/null; then
      echo "electron: 运行中"
    else
      echo "electron: 未运行"
      exit 1
    fi
    ;;
  *)
    echo "用法: $0 {start|stop|restart|status}"
    exit 1
    ;;
esac
