import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo

from backend import ticker
from backend.plugins import cues
from backend.plugins.cues import WATER_TEXT, half_hour_slot, in_half_hour_window, make_water_cue, peek_due


TZ = ZoneInfo("Asia/Shanghai")


def _at(hour: int, minute: int, second: int = 0) -> datetime:
    return datetime(2026, 8, 20, hour, minute, second, tzinfo=TZ)


def _water(slot: str = "2026-08-20T16:30", enabled: bool = True) -> dict:
    return {
        "id": "water",
        "title": "半点喝水",
        "text": WATER_TEXT,
        "every": "half_hour",
        "enabled": enabled,
        "builtin": True,
        "slot": slot,
    }


def _due(monkeypatch, items):
    async def _list(now=None):
        return list(items)

    monkeypatch.setattr(ticker, "list_recurring_due", _list)


def _all(monkeypatch, items):
    async def _list():
        return list(items)

    monkeypatch.setattr(ticker, "list_recurring", _list)


def test_half_hour_slot_on_the_hour():
    assert half_hour_slot(_at(10, 0, 12)) == "2026-08-20T10:00"


def test_half_hour_slot_at_half_past():
    assert half_hour_slot(_at(10, 30, 1)) == "2026-08-20T10:30"
    assert half_hour_slot(_at(10, 17, 0)) == "2026-08-20T10:00"


def test_window_only_on_hour_or_half():
    assert in_half_hour_window(_at(10, 30)) is True
    assert in_half_hour_window(_at(10, 0)) is True
    assert in_half_hour_window(_at(10, 17)) is False


def test_peek_due_water_once(tmp_path, monkeypatch):
    monkeypatch.setattr(cues, "STATE_PATH", tmp_path / "cues_state.json")
    _due(monkeypatch, [_water()])
    now = _at(16, 30, 8)
    first = asyncio.run(peek_due(now=now, enabled=True))
    assert first is not None
    assert first["kind"] == "water"
    assert first["text"] == WATER_TEXT
    assert first["demo"] is False
    cues.ack_cue(first["id"])
    again = asyncio.run(peek_due(now=now, enabled=True))
    assert again is None


def test_peek_due_disabled(tmp_path, monkeypatch):
    monkeypatch.setattr(cues, "STATE_PATH", tmp_path / "cues_state.json")
    _due(monkeypatch, [_water()])
    assert asyncio.run(peek_due(now=_at(16, 30), enabled=False)) is None


def test_peek_due_degrades_when_ticker_down(tmp_path, monkeypatch):
    monkeypatch.setattr(cues, "STATE_PATH", tmp_path / "cues_state.json")

    async def _none(now=None):
        return None

    monkeypatch.setattr(ticker, "list_recurring_due", _none)
    assert asyncio.run(peek_due(now=_at(16, 30), enabled=True)) is None


def test_demo_queue_and_ack(tmp_path, monkeypatch):
    monkeypatch.setattr(cues, "STATE_PATH", tmp_path / "cues_state.json")
    _all(monkeypatch, [_water(slot="")])
    _due(monkeypatch, [_water()])
    queued = asyncio.run(cues.queue_demo("water"))
    assert queued["demo"] is True
    assert queued["text"] == WATER_TEXT
    due = asyncio.run(peek_due(now=_at(16, 17), enabled=False))
    assert due is not None
    assert due["id"] == queued["id"]
    acked = cues.ack_cue(queued["id"])
    assert acked["ok"] is True
    assert asyncio.run(peek_due(now=_at(16, 17), enabled=False)) is None


def test_demo_falls_back_to_builtin_water_when_ticker_down(tmp_path, monkeypatch):
    monkeypatch.setattr(cues, "STATE_PATH", tmp_path / "cues_state.json")

    async def _none():
        return None

    monkeypatch.setattr(ticker, "list_recurring", _none)
    queued = asyncio.run(cues.queue_demo("water"))
    assert queued["kind"] == "water"
    assert queued["text"] == WATER_TEXT


def test_make_water_cue_text():
    cue = make_water_cue("2026-08-20T16:30")
    assert cue["text"] == "主人，该喝水了～！"
