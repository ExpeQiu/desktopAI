from __future__ import annotations

import uuid
from datetime import datetime, timezone

from backend import ticker
from backend.config import DATA_DIR, settings
from backend.logger import get_logger
from backend.services import runtime
from backend.store import delete_doc, load_doc, save_doc

log = get_logger("ox-steward.head")
NOTICE_PATH = DATA_DIR / "data" / "head.json"


def load_notice() -> dict:
    data = load_doc("head", {}, NOTICE_PATH)
    return data if isinstance(data, dict) else {}


def record_notice(kind: str, title: str, body: str) -> dict:
    payload = {
        "id": uuid.uuid4().hex[:10],
        "kind": kind or "chat",
        "title": (title or "消息")[:24],
        "body": (body or "").replace("\n", " ").strip()[:80],
        "at": datetime.now(timezone.utc).isoformat(),
    }
    save_doc("head", payload, NOTICE_PATH)
    log.info("head_notice", extra={"skill_name": "head", "run_id": payload["kind"]})
    return payload


def clear_notice() -> None:
    delete_doc("head", NOTICE_PATH)
    log.info("head_notice_cleared", extra={"skill_name": "head", "run_id": "notice"})


async def complete(kind: str, item_id: str) -> dict:
    kind = (kind or "").strip()
    item_id = (item_id or "").strip()
    if kind == "remind" and item_id:
        await ticker.complete_reminder(item_id)
    elif kind in {"chat", "notice"}:
        notice = load_notice()
        if not item_id or notice.get("id") == item_id:
            clear_notice()
    log.info("head_complete", extra={"skill_name": "head", "run_id": kind or "head"})
    return await resolve()


def _due_label(raw: str) -> str:
    return (raw or "").replace("T", " ")[:16]


def _card(base: dict, *, always: bool, completable: bool = False) -> dict:
    base["always_show"] = always
    base["completable"] = completable
    base.setdefault("id", "")
    return base


async def resolve() -> dict:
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
    reminders = await ticker.list_reminders()
    if reminders is None:
        log.warning("head_reminders_unavailable", extra={"skill_name": "head", "run_id": "ticker"})
    for item in reminders or []:
        candidates.append(
            {
                "ts": item.get("created_at") or "",
                "id": item.get("id") or "",
                "kind": "remind",
                "badge": "提醒",
                "title": item.get("title") or "",
                "body": _due_label(item.get("due_at") or ""),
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
