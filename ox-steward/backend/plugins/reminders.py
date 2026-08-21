from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from backend.config import DATA_DIR
from backend.logger import get_logger
from backend.schemas.models import Reminder, ReminderIn

log = get_logger("ox-steward.reminders")
DATA_PATH = DATA_DIR / "data" / "reminders.json"


def _load() -> list[dict]:
    if not DATA_PATH.exists():
        return []
    try:
        return json.loads(DATA_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []


def _save(items: list[dict]) -> None:
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    DATA_PATH.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def list_reminders(*, include_done: bool = False) -> list[Reminder]:
    items = [Reminder.model_validate(item) for item in _load()]
    if include_done:
        return items
    return [item for item in items if not item.done]


def add_reminder(payload: ReminderIn) -> Reminder:
    items = _load()
    reminder = Reminder(
        id=uuid.uuid4().hex[:10],
        created_at=datetime.now(timezone.utc).isoformat(),
        **payload.model_dump(),
    )
    items.append(reminder.model_dump())
    _save(items)
    log.info("reminder_added", extra={"skill_name": "remind", "run_id": reminder.id})
    return reminder


def delete_reminder(reminder_id: str) -> bool:
    items = _load()
    next_items = [item for item in items if item.get("id") != reminder_id]
    if len(next_items) == len(items):
        return False
    _save(next_items)
    return True


def complete_reminder(reminder_id: str) -> bool:
    items = _load()
    found = False
    for item in items:
        if item.get("id") != reminder_id:
            continue
        item["done"] = True
        found = True
        break
    if not found:
        return False
    _save(items)
    log.info("reminder_done", extra={"skill_name": "remind", "run_id": reminder_id})
    return True
