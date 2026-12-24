import asyncio

from backend import ticker
from backend.schemas.models import RuntimePatch
from backend.services import head as head_svc
from backend.services.runtime import patch


def _isolate(tmp_path, monkeypatch):
    from backend.services import runtime as runtime_mod

    monkeypatch.setattr(head_svc, "NOTICE_PATH", tmp_path / "head.json")
    monkeypatch.setattr(runtime_mod, "DATA_PATH", tmp_path / "runtime.json")


def _fake_reminders(monkeypatch, items):
    async def _list():
        return list(items)

    monkeypatch.setattr(ticker, "list_reminders", _list)


def _reminder(reminder_id="r1", title="开会", due_at="2026-08-21T09:00:00"):
    return {
        "id": reminder_id,
        "title": title,
        "due_at": due_at,
        "note": "",
        "created_at": "2026-08-20T09:00:00+00:00",
        "done": False,
    }


def test_default_head_is_latest(tmp_path, monkeypatch):
    _isolate(tmp_path, monkeypatch)
    _fake_reminders(monkeypatch, [])
    card = asyncio.run(head_svc.resolve())
    assert card["mode"] == "latest"
    assert card["kind"] == "idle"
    assert card["always_show"] is True


def test_latest_uses_newest_reminder(tmp_path, monkeypatch):
    _isolate(tmp_path, monkeypatch)
    _fake_reminders(monkeypatch, [_reminder()])
    card = asyncio.run(head_svc.resolve())
    assert card["kind"] == "remind"
    assert card["title"] == "开会"
    assert card["badge"] == "提醒"
    assert card["completable"] is True
    assert card["id"] == "r1"


def test_pin_text_overrides_latest(tmp_path, monkeypatch):
    _isolate(tmp_path, monkeypatch)
    _fake_reminders(monkeypatch, [_reminder()])
    patch(RuntimePatch(head_mode="pin", head_pin_text="今天写文档"))
    card = asyncio.run(head_svc.resolve())
    assert card["mode"] == "pin"
    assert card["body"] == "今天写文档"
    assert card["badge"] == "固定"


def test_record_notice_shows_as_latest(tmp_path, monkeypatch):
    _isolate(tmp_path, monkeypatch)
    _fake_reminders(monkeypatch, [])
    head_svc.record_notice("chat", "数字人", "你好，我是桌面数字人")
    card = asyncio.run(head_svc.resolve())
    assert card["kind"] == "chat"
    assert "数字人" in card["body"] or "你好" in card["body"]


def test_complete_hides_reminder(tmp_path, monkeypatch):
    _isolate(tmp_path, monkeypatch)
    items = [_reminder(reminder_id="r1", title="验收提醒")]
    completed: list[str] = []

    async def _complete(reminder_id):
        completed.append(reminder_id)
        items.clear()
        return True

    _fake_reminders(monkeypatch, items)
    monkeypatch.setattr(ticker, "complete_reminder", _complete)
    assert asyncio.run(head_svc.resolve())["title"] == "验收提醒"
    next_card = asyncio.run(head_svc.complete("remind", "r1"))
    assert completed == ["r1"]
    assert next_card["title"] != "验收提醒"
    assert next_card["kind"] == "idle"


def test_head_degrades_when_ticker_down(tmp_path, monkeypatch):
    _isolate(tmp_path, monkeypatch)

    async def _none():
        return None

    monkeypatch.setattr(ticker, "list_reminders", _none)
    card = asyncio.run(head_svc.resolve())
    assert card["kind"] == "idle"
