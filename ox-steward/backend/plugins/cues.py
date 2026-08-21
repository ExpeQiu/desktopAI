from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Optional

from backend.config import DATA_DIR
from backend.logger import get_logger
from backend.plugins import recurring
from backend.services import runtime as runtime_svc

log = get_logger("ox-steward.cues")
STATE_PATH = DATA_DIR / "data" / "cues_state.json"
WATER_TEXT = recurring.WATER_TEXT
WATER_KIND = "water"


def half_hour_slot(now: datetime) -> str:
    local = now.astimezone() if now.tzinfo else now
    minute = 0 if local.minute < 30 else 30
    return local.replace(minute=minute, second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M")


def in_half_hour_window(now: datetime) -> bool:
    local = now.astimezone() if now.tzinfo else now
    return local.minute in (0, 30)


def make_water_cue(slot: str, demo: bool = False) -> dict:
    return make_cue(recurring.water_builtin(), slot, demo=demo)


def make_cue(item: recurring.RecurringReminder, slot: str, demo: bool = False) -> dict:
    cue_id = f"demo-{uuid.uuid4().hex[:8]}" if demo else f"{item.id}:{slot}"
    kind = WATER_KIND if item.id == recurring.WATER_ID else "recurring"
    return {
        "id": cue_id,
        "kind": kind,
        "text": item.text,
        "slot": slot,
        "demo": demo,
        "recurring_id": item.id,
        "title": item.title,
    }


def _load_state() -> dict:
    empty = {"last_water_slot": "", "pending_demo": None, "last_slots": {}}
    if not STATE_PATH.exists():
        return empty
    try:
        raw = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return empty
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
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def _water_allowed(item: recurring.RecurringReminder, enabled: Optional[bool]) -> bool:
    if item.id != recurring.WATER_ID:
        return item.enabled
    if enabled is not None:
        return enabled
    return item.enabled and runtime_svc.load().water_remind


def peek_due(now: Optional[datetime] = None, enabled: Optional[bool] = None) -> Optional[dict]:
    moment = now or datetime.now().astimezone()
    state = _load_state()
    pending = state.get("pending_demo")
    if isinstance(pending, dict) and pending.get("id"):
        return pending
    last_slots = state.get("last_slots") or {}
    for item in recurring.list_recurring():
        if not _water_allowed(item, enabled):
            continue
        slot = recurring.current_slot(item, moment)
        if not slot:
            continue
        if last_slots.get(item.id) == slot:
            continue
        return make_cue(item, slot, demo=False)
    return None


def queue_demo(kind: str = WATER_KIND, recurring_id: str = "") -> dict:
    item_id = recurring_id or (recurring.WATER_ID if kind in (WATER_KIND, recurring.WATER_ID) else kind)
    item = recurring.get_recurring(item_id)
    if item is None:
        raise ValueError(f"暂不支持的动效: {kind}")
    slot = recurring.current_slot(item, datetime.now().astimezone()) or half_hour_slot(datetime.now().astimezone())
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
        kind = WATER_KIND if item_id == recurring.WATER_ID else "recurring"
        last_slots = state.setdefault("last_slots", {})
        last_slots[item_id] = slot
        if item_id == recurring.WATER_ID:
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
