from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from backend import ticker
from backend.config import DATA_DIR
from backend.logger import get_logger
from backend.store import load_doc, save_doc

log = get_logger("ox-steward.cues")
STATE_PATH = DATA_DIR / "data" / "cues_state.json"
WATER_ID = ticker.WATER_ID
WATER_KIND = "water"
WATER_TEXT = "主人，该喝水了～！"


def half_hour_slot(now: datetime) -> str:
    local = now.astimezone() if now.tzinfo else now
    minute = 0 if local.minute < 30 else 30
    return local.replace(minute=minute, second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M")


def in_half_hour_window(now: datetime) -> bool:
    local = now.astimezone() if now.tzinfo else now
    return local.minute in (0, 30)


def water_item(enabled: bool = True) -> dict:
    """DesktopTicker 不可用时的兜底内置喝水项，仅用于演示动效。"""
    return {
        "id": WATER_ID,
        "title": "半点喝水",
        "text": WATER_TEXT,
        "every": "half_hour",
        "minute": 0,
        "hour": 9,
        "weekday": 0,
        "month": 1,
        "monthday": 1,
        "enabled": enabled,
        "builtin": True,
        "created_at": "2026-08-20T00:00:00+00:00",
    }


def make_cue(item: dict, slot: str, demo: bool = False) -> dict:
    item_id = str(item.get("id") or "")
    cue_id = f"demo-{uuid.uuid4().hex[:8]}" if demo else f"{item_id}:{slot}"
    kind = WATER_KIND if item_id == WATER_ID else "recurring"
    return {
        "id": cue_id,
        "kind": kind,
        "text": item.get("text") or item.get("title") or "",
        "slot": slot,
        "demo": demo,
        "recurring_id": item_id,
        "title": item.get("title") or "",
    }


def make_water_cue(slot: str, demo: bool = False) -> dict:
    return make_cue(water_item(), slot, demo=demo)


def _load_state() -> dict:
    empty = {"last_water_slot": "", "pending_demo": None, "last_slots": {}}
    raw = load_doc("cues_state", empty, STATE_PATH)
    if not isinstance(raw, dict):
        return empty
    raw.setdefault("last_water_slot", "")
    raw.setdefault("pending_demo", None)
    raw.setdefault("last_slots", {})
    if not isinstance(raw["last_slots"], dict):
        raw["last_slots"] = {}
    if raw.get("last_water_slot") and "water" not in raw["last_slots"]:
        raw["last_slots"]["water"] = raw["last_water_slot"]
    return raw


def _save_state(state: dict) -> None:
    save_doc("cues_state", state, STATE_PATH)


def _allowed(item: dict, enabled: Optional[bool]) -> bool:
    """是否允许播放：以内置喝水项的显式开关为准，其余看 DesktopTicker 的 enabled。"""
    if enabled is not None and item.get("id") == WATER_ID:
        return enabled
    return bool(item.get("enabled", True))


async def peek_due(now: Optional[datetime] = None, enabled: Optional[bool] = None) -> Optional[dict]:
    """到期动效。是否到期由 DesktopTicker 判定，这里只负责去重与排队。"""
    state = _load_state()
    pending = state.get("pending_demo")
    if isinstance(pending, dict) and pending.get("id"):
        return pending
    moment = now or datetime.now().astimezone()
    due = await ticker.list_recurring_due(moment.isoformat())
    if due is None:
        log.warning("cues_ticker_unavailable", extra={"skill_name": "remind", "run_id": "ticker"})
        return None
    last_slots = state.get("last_slots") or {}
    for item in due:
        if not _allowed(item, enabled):
            continue
        slot = str(item.get("slot") or "")
        item_id = str(item.get("id") or "")
        if not slot or last_slots.get(item_id) == slot:
            continue
        return make_cue(item, slot, demo=False)
    return None


async def queue_demo(kind: str = WATER_KIND, recurring_id: str = "") -> dict:
    item_id = recurring_id or (WATER_ID if kind in (WATER_KIND, WATER_ID) else kind)
    items = await ticker.list_recurring()
    item = next((row for row in (items or []) if row.get("id") == item_id), None)
    if item is None and items is None and item_id == WATER_ID:
        item = water_item()
    if item is None:
        raise ValueError(f"暂不支持的动效: {kind}")
    now = datetime.now().astimezone()
    slot = str(item.get("slot") or "") or half_hour_slot(now)
    cue = make_cue(item, slot, demo=True)
    state = _load_state()
    state["pending_demo"] = cue
    _save_state(state)
    log.info(
        "cue_queued",
        extra={
            "skill_name": "remind",
            "scene_id": "remind",
            "run_id": cue["id"],
            "cue_kind": cue["kind"],
            "cue_id": cue["id"],
        },
    )
    return cue


def ack_cue(cue_id: str) -> dict:
    if not cue_id:
        return {"ok": False, "reason": "missing_id"}
    state = _load_state()
    pending = state.get("pending_demo") or {}
    kind = WATER_KIND
    slot = ""
    item_id = ""
    if isinstance(pending, dict) and pending.get("id") == cue_id:
        kind = str(pending.get("kind") or WATER_KIND)
        slot = str(pending.get("slot") or "")
        item_id = str(pending.get("recurring_id") or "")
        state["pending_demo"] = None
    elif ":" in cue_id:
        item_id, slot = cue_id.split(":", 1)
        kind = WATER_KIND if item_id == WATER_ID else "recurring"
        last_slots = state.setdefault("last_slots", {})
        last_slots[item_id] = slot
        if item_id == WATER_ID:
            state["last_water_slot"] = slot
    _save_state(state)
    log.info(
        "cue_played",
        extra={
            "skill_name": "remind",
            "scene_id": "remind",
            "run_id": cue_id,
            "cue_kind": kind,
            "cue_id": cue_id,
        },
    )
    return {"ok": True, "id": cue_id, "kind": kind, "slot": slot, "recurring_id": item_id}
