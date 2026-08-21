from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from backend.config import DATA_DIR, settings
from backend.logger import get_logger
from backend.plugins import reminders
from backend.services import runtime

log = get_logger("ox-steward.head")
NOTICE_PATH = DATA_DIR / "data" / "head.json"


def load_notice() -> dict:
    if not NOTICE_PATH.exists():
        return {}
    try:
        data = json.loads(NOTICE_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}


def record_notice(kind: str, title: str, body: str) -> dict:
    payload = {
        "id": uuid.uuid4().hex[:10],
        "kind": kind or "chat",
        "title": (title or "消息")[:24],
        "body": (body or "").replace("\n", " ").strip()[:80],
        "at": datetime.now(timezone.utc).isoformat(),
    }
    NOTICE_PATH.parent.mkdir(parents=True, exist_ok=True)
    NOTICE_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("head_notice", extra={"skill_name": "head", "run_id": payload["kind"]})
    return payload


def clear_notice() -> None:
    if NOTICE_PATH.exists():
        NOTICE_PATH.unlink()
    log.info("head_notice_cleared", extra={"skill_name": "head", "run_id": "notice"})


def complete(kind: str, item_id: str) -> dict:
    kind = (kind or "").strip()
    item_id = (item_id or "").strip()
    if kind == "remind" and item_id:
        reminders.complete_reminder(item_id)
    elif kind in {"chat", "notice"}:
        notice = load_notice()
        if not item_id or notice.get("id") == item_id:
            clear_notice()
    log.info("head_complete", extra={"skill_name": "head", "run_id": kind or "head"})
    return resolve()


def _due_label(raw: str) -> str:
    return (raw or "").replace("T", " ")[:16]


def _card(base: dict, *, always: bool, completable: bool = False) -> dict:
    base["always_show"] = always
    base["completable"] = completable
    base.setdefault("id", "")
    return base


def resolve() -> dict:
    prefs = runtime.load()
    mode = prefs.head_mode
    always = bool(prefs.head_always_show)

    if mode == "pin":
        text = (prefs.head_pin_text or "").strip()
        if text:
            card = _card(
                {
                    "mode": "pin",
                    "kind": "pin",
                    "badge": "固定",
                    "title": prefs.display_name or "数字人",
                    "body": text,
                },
                always=always,
            )
            log.info("head_resolve", extra={"skill_name": "head", "run_id": "pin"})
            return card
        mode = "latest"

    if mode == "quote":
        return _card(
            {
                "mode": "quote",
                "kind": "quote",
                "badge": "行情",
                "title": settings.quote_title,
                "body": "",
            },
            always=always,
        )

    candidates: list[dict] = []
    for item in reminders.list_reminders():
        candidates.append(
            {
                "ts": item.created_at,
                "id": item.id,
                "kind": "remind",
                "badge": "提醒",
                "title": item.title,
                "body": _due_label(item.due_at),
                "completable": True,
            }
        )
    notice = load_notice()
    if notice.get("body") or notice.get("title"):
        candidates.append(
            {
                "ts": notice.get("at") or "",
                "id": notice.get("id") or "",
                "kind": notice.get("kind") or "chat",
                "badge": "消息",
                "title": notice.get("title") or "消息",
                "body": notice.get("body") or "",
                "completable": True,
            }
        )
    if candidates:
        picked = max(candidates, key=lambda row: row.get("ts") or "")
        picked["mode"] = "latest"
        picked["always_show"] = always
        picked["completable"] = True
        log.info("head_resolve", extra={"skill_name": "head", "run_id": picked["kind"]})
        return picked

    return _card(
        {
            "mode": "latest",
            "kind": "idle",
            "badge": "消息",
            "title": prefs.display_name or "数字人",
            "body": "点我说话，右键有菜单",
        },
        always=always,
    )
