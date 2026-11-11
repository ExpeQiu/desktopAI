#!/usr/bin/env bash
# 把 dist/桌面小牛.app 装进 /Applications，供登录自启使用
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC_APP="${1:-$ROOT/dist/桌面小牛.app}"
DEST_APP="/Applications/桌面小牛.app"
DESKTOP_APP="$HOME/Desktop/桌面小牛.app"
LOG_DIR="$ROOT/logs"
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/install-app.log"

log() {
  echo "[install] $(date '+%Y-%m-%dT%H:%M:%S') $*" | tee -a "$LOG"
}

install_one() {
  local dest="$1"
  log "copy $SRC_APP -> $dest"
  rm -rf "$dest"
  cp -R "$SRC_APP" "$dest"
  xattr -cr "$dest" || true
  codesign --force --deep --sign - "$dest" || true
  chmod +x "$dest/Contents/MacOS/桌面小牛" || true
  chmod +x "$dest/Contents/Resources/ox-backend/ox-backend" || true
  find "$dest" -name '._*' -delete 2>/dev/null || true
  log "installed $dest"
}

if [[ ! -d "$SRC_APP" ]]; then
  log "FAIL: 未找到 $SRC_APP，请先 ./scripts/package-dmg.sh"
  exit 1
fi

log "quit running app"
osascript -e 'quit app "桌面小牛"' >/dev/null 2>&1 || true
pkill -f "桌面小牛.app/Contents/MacOS" >/dev/null 2>&1 || true
sleep 0.5

install_one "$DEST_APP"
# 桌面若有旧图标，一并覆盖，避免点到 8/21 的包
if [[ -d "$DESKTOP_APP" || -e "$DESKTOP_APP" ]]; then
  install_one "$DESKTOP_APP"
fi
ls -ld "$DEST_APP" "$DESKTOP_APP" 2>/dev/null | tee -a "$LOG"
