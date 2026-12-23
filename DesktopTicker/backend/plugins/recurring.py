from __future__ import annotations

import calendar
import uuid
from datetime import datetime, timezone
from typing import Optional

from backend.config import DATA_DIR
from backend.logger import get_logger
from backend.schemas.models import RecurringIn, RecurringPatch, RecurringReminder
from backend.store import load_doc, save_doc

log = get_logger("ox-steward.recurring")
DATA_PATH = DATA_DIR / "data" / "recurring.json"
WATER_ID = "water"
WATER_TEXT = "主人，该喝水了～！"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def water_builtin(*, enabled: bool = True) -> RecurringReminder:
    return RecurringReminder(
        id=WATER_ID,
        title="半点喝水",
        text=WATER_TEXT,
        every="half_hour",
        minute=0,
        hour=9,
        weekday=0,
        month=1,
        monthday=1,
        enabled=enabled,
        builtin=True,
        created_at="2026-08-20T00:00:00+00:00",
    )


def _load_raw() -> list[dict]:
    raw = load_doc("recurring", [], DATA_PATH)
    return raw if isinstance(raw, list) else []


def _save(items: list[dict]) -> None:
    save_doc("recurring", items, DATA_PATH)


def _normalize(payload: RecurringIn) -> RecurringIn:
    text = (payload.text or "").strip() or payload.title.strip()
    return payload.model_copy(update={"text": text, "title": payload.title.strip()})


def _ensure_water(items: list[dict], *, enabled: Optional[bool] = None) -> list[dict]:
    found = next((item for item in items if item.get("id") == WATER_ID), None)
    if found is None:
        builtin = water_builtin(enabled=True if enabled is None else enabled)
        items.insert(0, builtin.model_dump())
        return items
    found["builtin"] = True
    found.setdefault("title", "半点喝水")
    found.setdefault("text", WATER_TEXT)
    found.setdefault("every", "half_hour")
    if enabled is not None:
        found["enabled"] = enabled
    return items


def list_recurring() -> list[RecurringReminder]:
    items = _ensure_water(_load_raw())
    _save(items)
    return [RecurringReminder.model_validate(item) for item in items]


def get_recurring(item_id: str) -> Optional[RecurringReminder]:
    return next((item for item in list_recurring() if item.id == item_id), None)


def add_recurring(payload: RecurringIn) -> RecurringReminder:
    data = _normalize(payload)
    items = _ensure_water(_load_raw())
    reminder = RecurringReminder(
        id=uuid.uuid4().hex[:10],
        created_at=_now_iso(),
        builtin=False,
        **data.model_dump(),
    )
    items.append(reminder.model_dump())
    _save(items)
    log.info("recurring_added", extra={"skill_name": "remind", "run_id": reminder.id})
    return reminder


def patch_recurring(item_id: str, payload: RecurringPatch) -> Optional[RecurringReminder]:
    items = _ensure_water(_load_raw())
    target = next((item for item in items if item.get("id") == item_id), None)
    if target is None:
        return None
    updates = payload.model_dump(exclude_none=True)
    if "title" in updates:
        updates["title"] = updates["title"].strip()
    if "text" in updates:
        updates["text"] = (updates["text"] or "").strip() or target.get("title") or updates.get("title", "")
    if target.get("builtin"):
        updates.pop("every", None)
        updates["every"] = "half_hour"
    target.update(updates)
    _save(items)
    log.info("recurring_patched", extra={"skill_name": "remind", "run_id": item_id})
    return RecurringReminder.model_validate(target)


def delete_recurring(item_id: str) -> str:
    if item_id == WATER_ID:
        return "builtin"
    items = _load_raw()
    next_items = [item for item in items if item.get("id") != item_id]
    if len(next_items) == len(items):
        return "missing"
    _save(next_items)
    return "ok"


def set_enabled(item_id: str, enabled: bool) -> Optional[RecurringReminder]:
    return patch_recurring(item_id, RecurringPatch(enabled=enabled))


def clamp_monthday(year: int, month: int, monthday: int) -> int:
    last = calendar.monthrange(year, month)[1]
    return min(max(monthday, 1), last)


def describe(item: RecurringReminder) -> str:
    if item.every == "half_hour":
        return "整点与半点"
    if item.every == "hour":
        return f"每小时 {item.minute:02d} 分"
    weekdays = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
    clock = f"{item.hour:02d}:{item.minute:02d}"
    if item.every == "day":
        return f"每天 {clock}"
    if item.every == "week":
        return f"每{weekdays[item.weekday]} {clock}"
    if item.every == "month":
        return f"每月 {item.monthday} 日 {clock}"
    if item.every == "year":
        return f"每年 {item.month} 月 {item.monthday} 日 {clock}"
    return f"每{weekdays[item.weekday]} {clock}"


def current_slot(item: RecurringReminder, now: datetime) -> Optional[str]:
    local = now.astimezone() if now.tzinfo else now
    if item.every == "half_hour":
        if local.minute not in (0, 30):
            return None
        minute = 0 if local.minute < 30 else 30
        return local.replace(minute=minute, second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M")
    if item.every == "hour":
        if local.minute != item.minute:
            return None
        return local.replace(second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M")
    if local.hour != item.hour or local.minute != item.minute:
        return None
    if item.every == "day":
        return local.strftime("%Y-%m-%d")
    if item.every == "week":
        if local.weekday() != item.weekday:
            return None
        return local.strftime("%Y-%m-%d")
    if item.every == "month":
        if local.day != clamp_monthday(local.year, local.month, item.monthday):
            return None
        return local.strftime("%Y-%m-%d")
    if item.every == "year":
        if local.month != item.month:
            return None
        if local.day != clamp_monthday(local.year, local.month, item.monthday):
            return None
        return local.strftime("%Y-%m-%d")
    return None
