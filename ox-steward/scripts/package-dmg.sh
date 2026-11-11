#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$ROOT/logs" "$ROOT/dist"
LOG="$ROOT/logs/package-dmg.log"
exec > >(tee -a "$LOG") 2>&1
echo "[pack] start $(date '+%Y-%m-%dT%H:%M:%S')"
# 避免旧 DMG 仍挂载、旧 .app 占着文件导致用户打开到昨天的包
hdiutil detach "/Volumes/桌面小牛" -force >/dev/null 2>&1 || true
pkill -f "桌面小牛.app/Contents/MacOS" >/dev/null 2>&1 || true
sleep 0.4

PY=""
for candidate in python3.11 python3.12 python3.13; do
  if command -v "$candidate" >/dev/null 2>&1; then
    PY="$candidate"
    break
  fi
done
PY="${PY:-python3}"
echo "[pack] python=$PY $($PY --version 2>&1)"

STAGE="${OX_PACK_STAGE:-$HOME/Library/Caches/ox-steward-pack}"
echo "[pack] stage=$STAGE"
rm -rf "$STAGE"
mkdir -p "$STAGE/src"

rsync -a \
  --exclude '.venv/' \
  --exclude 'overlay/node_modules/' \
  --exclude 'overlay/dist-mac/' \
  --exclude 'overlay/build/' \
  --exclude 'logs/' \
  --exclude '.pytest_cache/' \
  --exclude 'dist/' \
  --exclude 'pack/dist/' \
  --exclude 'pack/build/' \
  --exclude '.run/' \
  --exclude '.git/' \
  --exclude '._*' \
  "$ROOT/" "$STAGE/src/"

SRC="$STAGE/src"
ICON_SRC="$SRC/overlay/renderer/assets/digital-human.png"
ICONSET="$SRC/overlay/build/icon.iconset"
mkdir -p "$ICONSET"
SQUARE="$SRC/overlay/build/icon-src.png"
sips -p 1406 1406 --padColor 071912 "$ICON_SRC" --out "$SQUARE" >/dev/null
sips -z 1024 1024 "$SQUARE" --out "$SQUARE" >/dev/null
icon_size() {
  sips -z "$1" "$1" "$SQUARE" --out "$ICONSET/$2" >/dev/null
}
icon_size 16 icon_16x16.png
icon_size 32 icon_16x16@2x.png
icon_size 32 icon_32x32.png
icon_size 64 icon_32x32@2x.png
icon_size 128 icon_128x128.png
icon_size 256 icon_128x128@2x.png
icon_size 256 icon_256x256.png
icon_size 512 icon_256x256@2x.png
icon_size 512 icon_512x512.png
icon_size 1024 icon_512x512@2x.png
iconutil -c icns "$ICONSET" -o "$SRC/overlay/build/icon.icns"
echo "[pack] icon ready"

VENV="$STAGE/.venv-pack"
"$PY" -m venv "$VENV"
# shellcheck disable=SC1091
source "$VENV/bin/activate"
python -m pip install -q -U pip
python -m pip install -q -r "$SRC/requirements.txt" "pyinstaller>=6.11,<7"
cd "$SRC"
python -m PyInstaller --noconfirm --clean \
  --distpath "$SRC/pack/dist" \
  --workpath "$SRC/pack/build" \
  "$SRC/pack/ox-backend.spec"
chmod +x "$SRC/pack/dist/ox-backend/ox-backend"
echo "[pack] backend frozen"

mkdir -p "$STAGE/data-smoke"
OX_ROOT="$SRC" OX_DATA_DIR="$STAGE/data-smoke" HOST=127.0.0.1 PORT=18765 \
  "$SRC/pack/dist/ox-backend/ox-backend" >"$STAGE/backend-smoke.log" 2>&1 &
BPID=$!
ok=0
for _ in $(seq 1 60); do
  if curl -sf "http://127.0.0.1:18765/health" >/dev/null; then
    ok=1
    break
  fi
  sleep 0.25
done
kill "$BPID" 2>/dev/null || true
wait "$BPID" 2>/dev/null || true
if [[ "$ok" != "1" ]]; then
  echo "[pack] 冻结后端健康检查失败，见 $STAGE/backend-smoke.log" >&2
  tail -n 80 "$STAGE/backend-smoke.log" >&2 || true
  exit 1
fi
echo "[pack] frozen backend health ok"

cd "$SRC/overlay"
export ELECTRON_MIRROR="${ELECTRON_MIRROR:-https://npmmirror.com/mirrors/electron/}"
export ELECTRON_BUILDER_BINARIES_MIRROR="${ELECTRON_BUILDER_BINARIES_MIRROR:-https://npmmirror.com/mirrors/electron-builder-binaries/}"
export CSC_IDENTITY_AUTO_DISCOVERY=false
export npm_config_cache="$STAGE/npm-cache"
mkdir -p "$npm_config_cache"
if [[ -d "$ROOT/overlay/node_modules" ]]; then
  rsync -a "$ROOT/overlay/node_modules/" "$SRC/overlay/node_modules/"
fi
npm install --no-fund --no-audit --cache "$npm_config_cache"
npx electron-builder --mac dir --arm64

APP="$(find "$SRC/overlay/dist-mac" -maxdepth 3 -name '*.app' -type d | head -n 1)"
if [[ -z "$APP" || ! -d "$APP" ]]; then
  echo "[pack] 未找到 .app" >&2
  ls -la "$SRC/overlay/dist-mac" >&2 || true
  exit 1
fi
echo "[pack] app=$APP"

codesign --force --deep --sign - "$APP" || true
xattr -cr "$APP" || true
chmod +x "$APP/Contents/Resources/ox-backend/ox-backend" || true

DMG_ROOT="$STAGE/dmg-root"
rm -rf "$DMG_ROOT"
mkdir -p "$DMG_ROOT"
cp -R "$APP" "$DMG_ROOT/"
ln -s /Applications "$DMG_ROOT/Applications"
codesign --force --deep --sign - "$DMG_ROOT/$(basename "$APP")" || true
xattr -cr "$DMG_ROOT/$(basename "$APP")" || true

OUT_APP="$ROOT/dist/$(basename "$APP")"
OUT_DMG="$ROOT/dist/OxSteward-0.1.1-arm64.dmg"
rm -rf "$OUT_APP" "$OUT_DMG"
cp -R "$APP" "$ROOT/dist/"
hdiutil create -volname "桌面小牛" -srcfolder "$DMG_ROOT" -ov -format UDZO "$OUT_DMG"
xattr -cr "$OUT_DMG" || true

ls -lh "$OUT_DMG" "$OUT_APP"
if [[ "${OX_INSTALL_APP:-1}" == "1" ]]; then
  "$ROOT/scripts/install-app.sh" "$OUT_APP"
fi
echo "[pack] done $(date '+%Y-%m-%dT%H:%M:%S')"
echo "[pack] dmg=$OUT_DMG"
echo "[pack] app=$OUT_APP"
