#!/usr/bin/env bash
# 安装 / 卸载 DesktopTicker 守护（LaunchAgent + KeepAlive）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PLIST_NAME="com.expe.desktopticker"
PLIST_PATH="$HOME/Library/LaunchAgents/${PLIST_NAME}.plist"
USER_ID="$(id -u)"
SERVICE_TARGET="gui/${USER_ID}"
SERVICE_ID="${SERVICE_TARGET}/${PLIST_NAME}"
HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8767}"
LOG_DIR="$ROOT/logs"
OUT_LOG="$LOG_DIR/daemon.out.log"
ERR_LOG="$LOG_DIR/daemon.err.log"

is_loaded() {
  launchctl print "$SERVICE_ID" >/dev/null 2>&1
}

stop_service() {
  launchctl bootout "$SERVICE_TARGET" "$PLIST_PATH" >/dev/null 2>&1 || true
  launchctl bootout "$SERVICE_ID" >/dev/null 2>&1 || true
}

write_plist() {
  mkdir -p "$HOME/Library/LaunchAgents" "$LOG_DIR" "$ROOT/.run"
  chmod +x "$ROOT/scripts/watch.sh" "$ROOT/scripts/daemon.sh" "$ROOT/scripts/start.sh" "$ROOT/scripts/stop.sh"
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
		<string>${ROOT}/scripts/watch.sh</string>
	</array>
	<key>WorkingDirectory</key>
	<string>${ROOT}</string>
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
		<string>json</string>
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
  for _ in $(seq 1 40); do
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
    load_service
    if wait_ready; then
      echo "[DesktopTicker] 守护已运行 http://$HOST:$PORT/health"
      echo "[DesktopTicker] plist: $PLIST_PATH"
    else
      echo "[DesktopTicker] 守护启动超时，见 $ERR_LOG 与 $ROOT/logs/desktop-ticker.log" >&2
      exit 1
    fi
    ;;
  stop|uninstall)
    echo "[DesktopTicker] 停止守护"
    stop_service
    ;;
  restart)
    "$0" stop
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
