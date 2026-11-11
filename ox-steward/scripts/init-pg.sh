#!/usr/bin/env bash
# 创建本机 ox_steward 库，并把 DATABASE_URL 写入安装态 / 开发态 .env
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
URL="${DATABASE_URL:-postgresql://expeqiu@127.0.0.1:5432/ox_steward}"
APP_ENV="$HOME/Library/Application Support/ox-steward/.env"
DEV_ENV="$ROOT/.env"
LOG="$ROOT/logs/init-pg.log"
mkdir -p "$ROOT/logs" "$HOME/Library/Application Support/ox-steward"

log() { echo "[init-pg] $(date '+%Y-%m-%dT%H:%M:%S') $*" | tee -a "$LOG"; }

upsert() {
  local file="$1" key="$2" value="$3"
  touch "$file"
  if grep -qE "^${key}=" "$file"; then
    log "keep $key in $file"
    return
  fi
  printf '\n%s=%s\n' "$key" "$value" >> "$file"
  log "set $key in $file"
}

export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v createdb >/dev/null 2>&1 && ! command -v psql >/dev/null 2>&1; then
  log "FAIL: 未找到 psql/createdb，请先 brew services start postgresql@17"
  exit 1
fi

if createdb ox_steward 2>/dev/null; then
  log "created database ox_steward"
else
  log "database ox_steward already exists or create skipped"
fi

if ! psql "$URL" -c 'SELECT 1' >/dev/null 2>&1; then
  log "FAIL: 连不上 $URL"
  exit 1
fi

upsert "$APP_ENV" "DATABASE_URL" "$URL"
upsert "$DEV_ENV" "DATABASE_URL" "$URL"
# 有 URL 即走 PG；验收脚本会覆盖 OX_STORE=json
log "ok url=$URL"
echo "$URL"
