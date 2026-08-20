from backend.plugins.reminders import add_reminder
from backend.schemas.models import ReminderIn, RuntimePatch
from backend.services import head as head_svc
from backend.services.runtime import patch


def test_default_head_is_latest(tmp_path, monkeypatch):
    monkeypatch.setattr(head_svc, "NOTICE_PATH", tmp_path / "head.json")
    from backend.plugins import reminders as reminders_mod
    from backend.services import runtime as runtime_mod

    monkeypatch.setattr(reminders_mod, "DATA_PATH", tmp_path / "reminders.json")
    monkeypatch.setattr(runtime_mod, "DATA_PATH", tmp_path / "runtime.json")
    card = head_svc.resolve()
    assert card["mode"] == "latest"
    assert card["kind"] == "idle"
    assert card["always_show"] is True


def test_latest_uses_newest_reminder(tmp_path, monkeypatch):
    from backend.plugins import reminders as reminders_mod
    from backend.services import runtime as runtime_mod

    monkeypatch.setattr(head_svc, "NOTICE_PATH", tmp_path / "head.json")
    monkeypatch.setattr(reminders_mod, "DATA_PATH", tmp_path / "reminders.json")
    monkeypatch.setattr(runtime_mod, "DATA_PATH", tmp_path / "runtime.json")
    add_reminder(ReminderIn(title="开会", due_at="2026-08-21T09:00:00"))
    card = head_svc.resolve()
    assert card["kind"] == "remind"
    assert card["title"] == "开会"
    assert card["badge"] == "提醒"
    assert card["completable"] is True
    assert card.get("id")


def test_pin_text_overrides_latest(tmp_path, monkeypatch):
    from backend.plugins import reminders as reminders_mod
    from backend.services import runtime as runtime_mod

    monkeypatch.setattr(head_svc, "NOTICE_PATH", tmp_path / "head.json")
    monkeypatch.setattr(reminders_mod, "DATA_PATH", tmp_path / "reminders.json")
    monkeypatch.setattr(runtime_mod, "DATA_PATH", tmp_path / "runtime.json")
    add_reminder(ReminderIn(title="开会", due_at="2026-08-21T09:00:00"))
    patch(RuntimePatch(head_mode="pin", head_pin_text="今天写文档"))
    card = head_svc.resolve()
    assert card["mode"] == "pin"
    assert card["body"] == "今天写文档"
    assert card["badge"] == "固定"


def test_record_notice_shows_as_latest(tmp_path, monkeypatch):
    from backend.plugins import reminders as reminders_mod
    from backend.services import runtime as runtime_mod

    monkeypatch.setattr(head_svc, "NOTICE_PATH", tmp_path / "head.json")
    monkeypatch.setattr(reminders_mod, "DATA_PATH", tmp_path / "reminders.json")
    monkeypatch.setattr(runtime_mod, "DATA_PATH", tmp_path / "runtime.json")
    head_svc.record_notice("chat", "数字人", "你好，我是桌面数字人")
    card = head_svc.resolve()
    assert card["kind"] == "chat"
    assert "数字人" in card["body"] or "你好" in card["body"]


def test_complete_hides_reminder(tmp_path, monkeypatch):
    from backend.plugins import reminders as reminders_mod
    from backend.services import runtime as runtime_mod

    monkeypatch.setattr(head_svc, "NOTICE_PATH", tmp_path / "head.json")
    monkeypatch.setattr(reminders_mod, "DATA_PATH", tmp_path / "reminders.json")
    monkeypatch.setattr(runtime_mod, "DATA_PATH", tmp_path / "runtime.json")
    item = add_reminder(ReminderIn(title="验收提醒", due_at="2026-08-21T09:00:00"))
    assert head_svc.resolve()["title"] == "验收提醒"
    next_card = head_svc.complete("remind", item.id)
    assert next_card["title"] != "验收提醒"
    assert next_card["kind"] == "idle"
