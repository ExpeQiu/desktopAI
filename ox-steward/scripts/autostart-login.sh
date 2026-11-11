#!/usr/bin/env bash
# 本机常驻入口。launchd 不能读外置盘 Lexar，因此打开「应用程序」里的桌面小牛。
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export LANG="${LANG:-en_US.UTF-8}"
export HOME="${HOME:-/Users/$(id -un)}"

APP="${OX_STEWARD_APP:-/Applications/桌面小牛.app}"
LOCAL_LOG_DIR="${HOME}/Library/Logs/ox-steward"
mkdir -p "$LOCAL_LOG_DIR"
LOG="$LOCAL_LOG_DIR/autostart.log"

log() {
  echo "[ox-steward] $(date '+%Y-%m-%dT%H:%M:%S') $*" | tee -a "$LOG"
}

log "autostart login begin uid=$(id -u) app=$APP"

if [[ ! -d "$APP" ]]; then
  log "autostart FAIL: 未找到 $APP，请先安装 DMG"
  exit 1
fi

log "autostart open app"
exec /usr/bin/open -ga "$APP"
