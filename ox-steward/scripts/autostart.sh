#!/usr/bin/env bash
# 安装 / 卸载 macOS 登录自启（LaunchAgent）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PLIST_NAME="com.expe.ox-steward.login"
PLIST_PATH="$HOME/Library/LaunchAgents/${PLIST_NAME}.plist"
USER_ID="$(id -u)"
SERVICE_TARGET="gui/${USER_ID}"
SERVICE_ID="${SERVICE_TARGET}/${PLIST_NAME}"
SUPPORT_DIR="$HOME/Library/Application Support/ox-steward"
INSTALLED_SH="$SUPPORT_DIR/autostart-login.sh"
LOG_DIR="$HOME/Library/Logs/ox-steward"
OUT_LOG="$LOG_DIR/autostart.launchd.out.log"
ERR_LOG="$LOG_DIR/autostart.launchd.err.log"

is_loaded() {
  launchctl print "$SERVICE_ID" >/dev/null 2>&1
}

stop_service() {
  launchctl bootout "$SERVICE_TARGET" "$PLIST_PATH" >/dev/null 2>&1 || true
  launchctl bootout "$SERVICE_ID" >/dev/null 2>&1 || true
  launchctl unload "$PLIST_PATH" >/dev/null 2>&1 || true
}

write_files() {
  mkdir -p "$HOME/Library/LaunchAgents" "$SUPPORT_DIR" "$LOG_DIR"
  cp "$ROOT/scripts/autostart-login.sh" "$INSTALLED_SH"
  chmod +x "$INSTALLED_SH" "$ROOT/scripts/autostart-login.sh"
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
		<string>${INSTALLED_SH}</string>
	</array>
	<key>RunAtLoad</key>
	<true/>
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
		<key>OX_STEWARD_APP</key>
		<string>/Applications/桌面小牛.app</string>
	</dict>
</dict>
</plist>
EOF
}

load_service() {
  launchctl enable "$SERVICE_ID" >/dev/null 2>&1 || true
  if launchctl bootstrap "$SERVICE_TARGET" "$PLIST_PATH" >/dev/null 2>&1 || launchctl load "$PLIST_PATH" >/dev/null 2>&1; then
    return 0
  fi
  return 1
}

case "${1:-install}" in
  install|start)
    echo "[ox-steward] 安装登录自启 $PLIST_NAME"
    write_files
    stop_service
    if load_service; then
      sleep 1
      if is_loaded; then
        echo "[ox-steward] 已启用：$PLIST_PATH"
        echo "[ox-steward] 入口：$INSTALLED_SH"
        echo "[ox-steward] 下次登录会打开「应用程序 / 桌面小牛」"
        echo "[ox-steward] 日志：$LOG_DIR/autostart.log"
        exit 0
      fi
    fi
    echo "[ox-steward] 安装失败，见 $ERR_LOG" >&2
    exit 1
    ;;
  uninstall|stop)
    echo "[ox-steward] 关闭登录自启"
    stop_service
    rm -f "$PLIST_PATH"
    if is_loaded; then
      echo "[ox-steward] 卸载失败" >&2
      exit 1
    fi
    echo "[ox-steward] 已关闭"
    ;;
  restart)
    write_files
    stop_service
    load_service
    sleep 1
    if is_loaded; then
      echo "[ox-steward] 已重启自启"
    else
      echo "[ox-steward] 重启失败" >&2
      exit 1
    fi
    ;;
  status)
    echo "plist: $PLIST_PATH"
    if [[ -f "$PLIST_PATH" ]]; then
      echo "plist: 存在"
    else
      echo "plist: 不存在"
    fi
    if is_loaded; then
      echo "launchd: 已加载（登录后会启动）"
    else
      echo "launchd: 未加载"
      exit 1
    fi
    ;;
  *)
    echo "用法: $0 {install|uninstall|restart|status}"
    echo "  install    写入 LaunchAgent 并启用登录自启"
    echo "  uninstall  卸载登录自启"
    echo "  restart    重载 LaunchAgent"
    echo "  status     查看状态"
    exit 1
    ;;
esac
