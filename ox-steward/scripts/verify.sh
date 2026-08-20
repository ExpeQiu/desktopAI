#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

export OX_HEADLESS=1
export OX_OVERLAY=0
export AI_MOCK_MODE=true
export STEWARD_BACKEND=mock
export QUOTE_SOURCE=mock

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
check_json 'import json; d=json.load(open("/tmp/ox-quote.json")); assert abs(float(d["price"])-3930.81)<0.001' "mock 行情不是约定值"
pass "quote mock"

created="$(curl -sf -X POST "$BASE/api/v1/reminders" \
  -H "Content-Type: application/json" \
  -d '{"title":"验收提醒","due_at":"2026-08-21T09:00:00"}')"
printf '%s' "$created" > /tmp/ox-remind.json
check_json 'import json; d=json.load(open("/tmp/ox-remind.json")); assert d.get("title")=="验收提醒"' "提醒创建失败"
pass "reminder 创建"

curl -sf -X PATCH "$BASE/api/v1/maintain/runtime" \
  -H "Content-Type: application/json" \
  -d '{"head_mode":"latest"}' >/dev/null

head="$(curl -sf "$BASE/api/v1/head")"
printf '%s' "$head" > /tmp/ox-head.json
check_json 'import json; d=json.load(open("/tmp/ox-head.json")); assert d.get("mode")=="latest"; assert d.get("title")=="验收提醒"; assert d.get("completable") is True; assert d.get("id")' "头顶未显示最近提醒"
pass "head 最近提醒"

done="$(curl -sf -X POST "$BASE/api/v1/head/complete" \
  -H "Content-Type: application/json" \
  -d "$(python3 -c 'import json; d=json.load(open("/tmp/ox-head.json")); print(json.dumps({"kind": d["kind"], "id": d["id"]}))')" )"
printf '%s' "$done" > /tmp/ox-head-done.json
check_json 'import json; d=json.load(open("/tmp/ox-head-done.json")); assert d.get("title")!="验收提醒"' "完成后面顶仍显示该提醒"
pass "head 完成"

created2="$(curl -sf -X POST "$BASE/api/v1/reminders" \
  -H "Content-Type: application/json" \
  -d '{"title":"验收提醒","due_at":"2026-08-21T09:00:00"}')"
printf '%s' "$created2" > /tmp/ox-remind.json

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

curl -sf "$BASE/overlay/maintain.html" | grep -q '维护面板' || fail "维护面板页面未挂载"
[[ -f "$ROOT/overlay/renderer/maintain.html" ]] || fail "maintain.html 文件缺失"
pass "maintain 页面"

curl -sf -D /tmp/ox-cors.h -o /tmp/ox-cors.json -H "Origin: null" "$BASE/api/v1/maintain/status" >/dev/null \
  || fail "Origin null 的 maintain/status 失败"
grep -qi "access-control-allow-origin" /tmp/ox-cors.h || fail "file 源 CORS 未放行"
pass "maintain CORS"

status="$(curl -sf "$BASE/api/v1/maintain/status")"
printf '%s' "$status" > /tmp/ox-maintain.json
check_json 'import json; d=json.load(open("/tmp/ox-maintain.json")); assert d.get("ok") is True; assert d.get("backend")=="mock"; assert "digital-human.png" in d.get("avatars",[]); assert any(s.get("scene_id")=="steward" for s in d.get("scenes",[])); assert any(s.get("name")=="steward" for s in d.get("skills",[]))' "maintain/status 不完整"
pass "maintain status"

patched="$(curl -sf -X PATCH "$BASE/api/v1/maintain/runtime" \
  -H "Content-Type: application/json" \
  -d '{"display_name":"验收数字人","walk_speed":1.5}')"
printf '%s' "$patched" > /tmp/ox-runtime.json
check_json 'import json; d=json.load(open("/tmp/ox-runtime.json")); assert d.get("display_name")=="验收数字人"; assert abs(float(d.get("walk_speed"))-1.5)<0.001' "runtime 保存失败"
pass "maintain runtime"

logs="$(curl -sf "$BASE/api/v1/maintain/logs?limit=20")"
printf '%s' "$logs" > /tmp/ox-logs.json
check_json 'import json; d=json.load(open("/tmp/ox-logs.json")); assert d.get("ok") is True; assert isinstance(d.get("items"), list)' "maintain/logs 失败"
pass "maintain logs"

curl -sf -X PATCH "$BASE/api/v1/maintain/runtime" \
  -H "Content-Type: application/json" \
  -d '{"display_name":"数字人","walk_speed":1.2}' >/dev/null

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

PYTHONPATH="$ROOT" "$ROOT/.venv/bin/python" -m pytest "$ROOT/tests/test_maintain.py" "$ROOT/tests/test_scenes.py" "$ROOT/tests/test_cues.py" "$ROOT/tests/test_head.py" -q || fail "pytest 未通过"
pass "pytest"

"$ROOT/scripts/stop.sh" >/dev/null 2>&1 || true
echo "[verify] ALL PASSED"
