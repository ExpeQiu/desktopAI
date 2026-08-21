from datetime import datetime
from zoneinfo import ZoneInfo

from backend.plugins import recurring
from backend.plugins.recurring import current_slot, describe, water_builtin
from backend.schemas.models import RecurringIn, RecurringPatch


TZ = ZoneInfo("Asia/Shanghai")


def _at(hour: int, minute: int) -> datetime:
    return datetime(2026, 8, 21, hour, minute, 8, tzinfo=TZ)


def test_water_builtin_always_listed(tmp_path, monkeypatch):
    monkeypatch.setattr(recurring, "DATA_PATH", tmp_path / "recurring.json")
    items = recurring.list_recurring()
    assert items[0].id == "water"
    assert items[0].every == "half_hour"
    assert items[0].builtin is True


def test_add_daily_and_delete(tmp_path, monkeypatch):
    monkeypatch.setattr(recurring, "DATA_PATH", tmp_path / "recurring.json")
    item = recurring.add_recurring(RecurringIn(
        title="午休",
        text="该午休了",
        every="day",
        hour=12,
        minute=0,
    ))
    ids = [x.id for x in recurring.list_recurring()]
    assert item.id in ids
    assert describe(item) == "每天 12:00"
    assert recurring.delete_recurring(item.id) == "ok"
    assert recurring.delete_recurring("water") == "builtin"


def test_half_hour_and_daily_slots():
    water = water_builtin()
    assert current_slot(water, _at(10, 30)) == "2026-08-21T10:30"
    assert current_slot(water, _at(10, 17)) is None
    daily = RecurringIn(title="吃药", every="day", hour=9, minute=0)
    item = recurring.RecurringReminder(
        id="meds",
        created_at="t",
        **daily.model_dump(),
    )
    assert current_slot(item, _at(9, 0)) == "2026-08-21"
    assert current_slot(item, _at(9, 1)) is None


def test_week_slot_monday():
    item = recurring.RecurringReminder(
        id="stand",
        title="站会",
        text="站会",
        every="week",
        weekday=4,
        hour=18,
        minute=0,
        created_at="t",
    )
    friday = datetime(2026, 8, 21, 18, 0, tzinfo=TZ)
    thursday = datetime(2026, 8, 20, 18, 0, tzinfo=TZ)
    assert friday.weekday() == 4
    assert current_slot(item, friday) == "2026-08-21"
    assert current_slot(item, thursday) is None


def test_patch_enable(tmp_path, monkeypatch):
    monkeypatch.setattr(recurring, "DATA_PATH", tmp_path / "recurring.json")
    patched = recurring.patch_recurring("water", RecurringPatch(enabled=False))
    assert patched is not None
    assert patched.enabled is False
    assert patched.every == "half_hour"
