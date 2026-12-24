#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

export OX_HEADLESS=1
export OX_OVERLAY=0
export AI_MOCK_MODE=true
export STEWARD_BACKEND=mock
export QUOTE_SOURCE=mock
export OX_STORE=json

"$ROOT/scripts/stop.sh" >/dev/null 2>&1 || true
"$ROOT/scripts/start.sh" local

HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8765}"
BASE="http://$HOST:$PORT"
fail() { echo "[verify] FAIL: $*" >&2; "$ROOT/scripts/stop.sh" >/dev/null 2>&1 || true; exit 1; }
pass() { echo "[verify] OK: $*"; }
check_json() {
  python3 -c "$1" || fail "$2"
}

# 行情、提醒、周期提醒、记事已由 DesktopTicker 提供，验收需要它在跑。
TICKER="${TICKER_URL:-http://127.0.0.1:8768}"
curl -sf "$TICKER/health" >/dev/null || fail "DesktopTicker 未运行（$TICKER）"
pass "DesktopTicker 在线"

health="$(curl -sf "$BASE/health" || true)"
printf '%s' "$health" > /tmp/ox-health.json
check_json 'import json; d=json.load(open("/tmp/ox-health.json")); assert d.get("ok") is True; assert d.get("backend")=="mock"' "/health 未通过"
pass "health mock"

scenes="$(curl -sf "$BASE/api/v1/scenes")"
printf '%s' "$scenes" > /tmp/ox-scenes.json
check_json 'import json; d=json.load(open("/tmp/ox-scenes.json")); assert any(x.get("scene_id")=="steward" for x in d)' "未列出 steward 场景"
pass "scenes 列表"

chat="$(curl -sf -X POST "$BASE/api/v1/chat" \
  -H "Content-Type: application/json" \
  -d '{"user_message":"你好","scene_id":"steward"}')"
printf '%s' "$chat" > /tmp/ox-chat.json
check_json 'import json; d=json.load(open("/tmp/ox-chat.json")); assert d.get("scene_id")=="steward"; assert "数字人" in d.get("reply",""); assert d.get("backend")=="mock"' "chat 未走 steward / mock 回复不符合管家模板"
pass "mock chat"

missing="$(curl -s -o /tmp/ox-briefing.json -w "%{http_code}" -X POST "$BASE/api/v1/chat" \
  -H "Content-Type: application/json" \
  -d '{"user_message":"给我简报","scene_id":"briefing"}')"
[[ "$missing" == "400" ]] || fail "缺 required_context 应变 400，实际 $missing"
check_json 'import json; d=json.load(open("/tmp/ox-briefing.json")); assert "missing_context" in str(d)' "400 响应未说明 missing_context"
pass "缺上下文 400"

quote="$(curl -sf "$BASE/api/v1/quotes")"
printf '%s' "$quote" > /tmp/ox-quote.json
check_json 'import json; d=json.load(open("/tmp/ox-quote.json")); assert "price" in d and d.get("title")' "行情转发失败"
pass "quote 转发"

curl -sf -X PATCH "$BASE/api/v1/maintain/runtime" \
  -H "Content-Type: application/json" \
  -d '{"head_mode":"latest"}' >/dev/null

head="$(curl -sf "$BASE/api/v1/head")"
printf '%s' "$head" > /tmp/ox-head.json
check_json 'import json; d=json.load(open("/tmp/ox-head.json")); assert d.get("mode")=="latest"; assert d.get("kind") in ("idle","remind","chat"); assert "completable" in d' "头顶未返回最近消息卡片"
pass "head 最近消息（提醒来自 DesktopTicker）"

pinned="$(curl -sf -X PATCH "$BASE/api/v1/maintain/runtime" \
  -H "Content-Type: application/json" \
  -d '{"head_mode":"pin","head_pin_text":"长期文案","head_always_show":true}')"
printf '%s' "$pinned" > /tmp/ox-head-pin.json
check_json 'import json; d=json.load(open("/tmp/ox-head-pin.json")); assert d.get("head_mode")=="pin"; assert d.get("head_pin_text")=="长期文案"' "固定文案保存失败"
headpin="$(curl -sf "$BASE/api/v1/head")"
printf '%s' "$headpin" > /tmp/ox-head-pin-view.json
check_json 'import json; d=json.load(open("/tmp/ox-head-pin-view.json")); assert d.get("mode")=="pin"; assert d.get("body")=="长期文案"' "头顶未显示固定文案"
pass "head 固定文案"

curl -sf -X PATCH "$BASE/api/v1/maintain/runtime" \
  -H "Content-Type: application/json" \
  -d '{"head_mode":"latest","head_pin_text":""}' >/dev/null

tools="$(curl -sf "$BASE/api/v1/tools")"
printf '%s' "$tools" > /tmp/ox-tools.json
check_json 'import json; d=json.load(open("/tmp/ox-tools.json")); assert "get_quote" in d.get("tools",[])' "工具列表缺少 get_quote"
pass "tools 列表"

curl -sf "$BASE/overlay/" | grep -q '完成' || fail "头顶缺少完成按钮"
pass "overlay 页面"

curl -sf "$BASE/overlay/" | grep -q 'data-tab="journal"' || fail "右侧面板缺少记事 Tab"
curl -sf "$BASE/overlay/" | grep -q '>记事<' || fail "Tab 文案未改为记事"
! curl -sf "$BASE/overlay/" | grep -q 'data-tab="settings"' || fail "设置 Tab 仍在"
pass "overlay 记事页"

curl -sf "$BASE/overlay/" | grep -q 'id="remindList"' || fail "右侧提醒列表缺失"
curl -sf "$BASE/overlay/" | grep -q 'id="remindForm"' && fail "右侧提醒仍有追加入口"
curl -sf "$BASE/overlay/maintain.html" | grep -q 'id="remindForm"' || fail "维护面板日程追加入口丢失"
pass "右侧提醒只读列表"

journal="$(curl -sf "$BASE/api/v1/journal")"
printf '%s' "$journal" > /tmp/ox-journal.json
check_json 'import json; d=json.load(open("/tmp/ox-journal.json")); assert "date" in d and "content" in d' "记事转发失败"
pass "journal 转发（只读）"

curl -sf "$BASE/overlay/maintain.html" | grep -q '维护面板' || fail "维护面板页面未挂载"
[[ -f "$ROOT/overlay/renderer/maintain.html" ]] || fail "maintain.html 文件缺失"
curl -sf "$BASE/overlay/maintain.html" | grep -q 'data-page="remind">日程<' || fail "日程 Tab 未改名"
curl -sf "$BASE/overlay/maintain.html" | grep -q 'data-page="recurring">提醒<' || fail "周期提醒未改名为提醒"
curl -sf "$BASE/overlay/maintain.html" | grep -q 'data-page="journal">记事<' || fail "维护面板缺少记事 Tab"
curl -sf "$BASE/overlay/maintain.html" | grep -q 'id="page-journal"' || fail "记事页未挂载"
pass "maintain 页面"

curl -sf -D /tmp/ox-cors.h -o /tmp/ox-cors.json -H "Origin: null" "$BASE/api/v1/maintain/status" >/dev/null \
  || fail "Origin null 的 maintain/status 失败"
grep -qi "access-control-allow-origin" /tmp/ox-cors.h || fail "file 源 CORS 未放行"
pass "maintain CORS"

status="$(curl -sf "$BASE/api/v1/maintain/status")"
printf '%s' "$status" > /tmp/ox-maintain.json
check_json 'import json; d=json.load(open("/tmp/ox-maintain.json")); assert d.get("ok") is True; assert d.get("backend")=="mock"; assert d.get("data_dir"); assert "digital-human.png" in d.get("avatars",[]); assert any(s.get("scene_id")=="steward" for s in d.get("scenes",[])); assert any(s.get("name")=="steward" for s in d.get("skills",[]))' "maintain/status 不完整"
pass "maintain status"

patched="$(curl -sf -X PATCH "$BASE/api/v1/maintain/runtime" \
  -H "Content-Type: application/json" \
  -d '{"display_name":"验收数字人","walk_speed":1.5}')"
printf '%s' "$patched" > /tmp/ox-runtime.json
check_json 'import json; d=json.load(open("/tmp/ox-runtime.json")); assert d.get("display_name")=="验收数字人"; assert abs(float(d.get("walk_speed"))-1.5)<0.001' "runtime 保存失败"
pass "maintain runtime"

pose="$(curl -sf -X PATCH "$BASE/api/v1/maintain/runtime" \
  -H "Content-Type: application/json" \
  -d '{"pose_action":"sit"}')"
printf '%s' "$pose" > /tmp/ox-pose.json
check_json 'import json; d=json.load(open("/tmp/ox-pose.json")); assert d.get("pose_action")=="sit"; assert d.get("walk_wanted") is False' "姿态保存失败"
pass "maintain pose_action"

curl -sf -H 'Cache-Control: no-cache' "$BASE/overlay/maintain.js?v=0.1.1" | grep -q '翻跟头' || fail "维护面板缺少姿态动作"
curl -sf -H 'Cache-Control: no-cache' "$BASE/overlay/maintain.js?v=0.1.1" | grep -q 'poseThumb' || fail "维护面板缺少姿态示例图"
curl -sf -H 'Cache-Control: no-cache' "$BASE/overlay/maintain.js?v=0.1.1" | grep -q 'syncRuntime' || fail "维护面板未向桌面同步姿态"
grep -q 'runtime-sync' "$ROOT/overlay/main.js" || fail "主进程缺少 runtime 同步通道"
grep -q 'overlayUrl("maintain.html")' "$ROOT/overlay/main.js" || fail "维护面板未与桌面同源加载"
curl -sf -H 'Cache-Control: no-cache' "$BASE/overlay/assets/digital-human-sit.png?v=0.1.1" -o /dev/null || fail "坐下姿态图缺失"
pass "pose assets"

logs="$(curl -sf "$BASE/api/v1/maintain/logs?limit=20")"
printf '%s' "$logs" > /tmp/ox-logs.json
check_json 'import json; d=json.load(open("/tmp/ox-logs.json")); assert d.get("ok") is True; assert isinstance(d.get("items"), list)' "maintain/logs 失败"
pass "maintain logs"

curl -sf -X PATCH "$BASE/api/v1/maintain/runtime" \
  -H "Content-Type: application/json" \
  -d '{"display_name":"数字人","walk_speed":1.2,"pose_action":"idle"}' >/dev/null

demo="$(curl -sf -X POST "$BASE/api/v1/cues/play" \
  -H "Content-Type: application/json" \
  -d '{"kind":"water","demo":true}')"
printf '%s' "$demo" > /tmp/ox-cue.json
check_json 'import json; d=json.load(open("/tmp/ox-cue.json")); assert d.get("kind")=="water"; assert "该喝水了" in d.get("text","")' "喝水演示排队失败"
pass "cue demo 排队"

due="$(curl -sf "$BASE/api/v1/cues/due")"
printf '%s' "$due" > /tmp/ox-due.json
check_json 'import json; d=json.load(open("/tmp/ox-due.json")); c=d.get("cue") or {}; assert c.get("kind")=="water"; assert c.get("demo") is True' "到期 cue 未返回演示"
pass "cue due"

cue_id="$(python3 -c 'import json; print(json.load(open("/tmp/ox-due.json"))["cue"]["id"])')"
curl -sf -X POST "$BASE/api/v1/cues/ack" \
  -H "Content-Type: application/json" \
  -d "{\"id\":\"$cue_id\"}" >/dev/null
pass "cue ack"

curl -sf "$BASE/overlay/" | grep -q '该喝水了' || fail "悬浮层缺少喝水气泡"
pass "overlay 喝水气泡"

overlay="$(curl -sf "$BASE/overlay/")"
echo "$overlay" | grep -q 'data-action="maintain">维护面板<' || fail "右键缺少维护面板"
echo "$overlay" | grep -q 'data-action="quit">退出<' || fail "右键缺少退出"
echo "$overlay" | grep -q 'data-action="pose"' && fail "右键仍含姿态动作"
echo "$overlay" | grep -q '打开对话' && fail "右键仍含打开对话"
pass "右键仅维护面板与退出"

grep -q 'setAlwaysOnTop(true, "normal", -1)' "$ROOT/overlay/main.js" || fail "悬浮层未落到桌面之上、应用之下"
grep -q 'set-ime-composing' "$ROOT/overlay/main.js" || fail "缺少组字时关闭置顶"
grep -q 'setImeComposing' "$ROOT/overlay/preload.js" || fail "preload 未暴露输入法组字"
pass "桌面层级与输入法组字"

PYTHONPATH="$ROOT" "$ROOT/.venv/bin/python" -m pytest "$ROOT/tests" -q || fail "pytest 未通过"
pass "pytest"

"$ROOT/scripts/stop.sh" >/dev/null 2>&1 || true
echo "[verify] ALL PASSED"
