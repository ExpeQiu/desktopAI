from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Optional

from backend.config import ROOT
from backend.logger import get_logger
from backend.services import runtime as runtime_svc

log = get_logger("ox-steward.cues")
STATE_PATH = ROOT / "data" / "cues_state.json"
WATER_TEXT = "主人，该喝水了～！"
WATER_KIND = "water"


def half_hour_slot(now: datetime) -> str:
    local = now.astimezone() if now.tzinfo else now
    minute = 0 if local.minute < 30 else 30
    return local.replace(minute=minute, second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M")


def in_half_hour_window(now: datetime) -> bool:
    local = now.astimezone() if now.tzinfo else now
    return local.minute in (0, 30)


def make_water_cue(slot: str, demo: bool = False) -> dict:
    cue_id = f"demo-{uuid.uuid4().hex[:8]}" if demo else f"water:{slot}"
    return {
        "id": cue_id,
        "kind": WATER_KIND,
        "text": WATER_TEXT,
        "slot": slot,
        "demo": demo,
    }


def _load_state() -> dict:
    if not STATE_PATH.exists():
        return {"last_water_slot": "", "pending_demo": None}
    try:
        raw = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"last_water_slot": "", "pending_demo": None}
    if not isinstance(raw, dict):
        return {"last_water_slot": "", "pending_demo": None}
    raw.setdefault("last_water_slot", "")
    raw.setdefault("pending_demo", None)
    return raw


def _save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def peek_due(now: Optional[datetime] = None, enabled: Optional[bool] = None) -> Optional[dict]:
    moment = now or datetime.now().astimezone()
    water_on = runtime_svc.load().water_remind if enabled is None else enabled
    state = _load_state()
    pending = state.get("pending_demo")
    if isinstance(pending, dict) and pending.get("id"):
        return pending
    if not water_on or not in_half_hour_window(moment):
        return None
    slot = half_hour_slot(moment)
    if state.get("last_water_slot") == slot:
        return None
    return make_water_cue(slot, demo=False)


def queue_demo(kind: str = WATER_KIND) -> dict:
    if kind != WATER_KIND:
        raise ValueError(f"暂不支持的动效: {kind}")
    slot = half_hour_slot(datetime.now().astimezone())
    cue = make_water_cue(slot, demo=True)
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
    if isinstance(pending, dict) and pending.get("id") == cue_id:
        kind = str(pending.get("kind") or WATER_KIND)
        slot = str(pending.get("slot") or "")
        state["pending_demo"] = None
    if cue_id.startswith("water:"):
        slot = cue_id.split(":", 1)[1]
        state["last_water_slot"] = slot
        kind = WATER_KIND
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
    return {"ok": True, "id": cue_id, "kind": kind, "slot": slot}
