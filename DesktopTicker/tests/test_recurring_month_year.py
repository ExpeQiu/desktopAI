from datetime import datetime

from backend.plugins.recurring import current_slot, describe
from backend.schemas.models import RecurringIn, RecurringReminder


def make_item(**kwargs) -> RecurringReminder:
    payload = {
        "id": "cycle-1",
        "title": "房租",
        "text": "交房租",
        "every": "month",
        "hour": 9,
        "minute": 30,
        "weekday": 0,
        "month": 1,
        "monthday": 31,
        "enabled": True,
        "builtin": False,
        "created_at": "2026-01-01T00:00:00+00:00",
    }
    payload.update(kwargs)
    return RecurringReminder.model_validate(payload)


def test_schema_accepts_month_and_year():
    month = RecurringIn(title="房租", every="month", hour=9, minute=0, monthday=23)
    year = RecurringIn(title="生日", every="year", hour=21, minute=0, month=12, monthday=25)
    assert month.every == "month"
    assert year.every == "year"


def test_month_slot_matches_monthday_and_clamps_short_month():
    item = make_item(every="month", monthday=31, hour=9, minute=30)
    assert current_slot(item, datetime(2026, 1, 31, 9, 30)) == "2026-01-31"
    assert current_slot(item, datetime(2026, 2, 28, 9, 30)) == "2026-02-28"
    assert current_slot(item, datetime(2026, 2, 27, 9, 30)) is None
    assert current_slot(item, datetime(2026, 4, 30, 9, 30)) == "2026-04-30"
    assert current_slot(item, datetime(2026, 1, 31, 9, 31)) is None


def test_year_slot_matches_month_day_and_leap_day():
    item = make_item(every="year", month=2, monthday=29, hour=8, minute=0)
    assert current_slot(item, datetime(2028, 2, 29, 8, 0)) == "2028-02-29"
    assert current_slot(item, datetime(2026, 2, 28, 8, 0)) == "2026-02-28"
    assert current_slot(item, datetime(2026, 3, 1, 8, 0)) is None
    assert current_slot(item, datetime(2026, 2, 28, 8, 1)) is None


def test_describe_month_and_year():
    assert describe(make_item(every="month", monthday=23, hour=9, minute=0)) == "每月 23 日 09:00"
    assert describe(make_item(every="year", month=12, monthday=25, hour=21, minute=0)) == "每年 12 月 25 日 21:00"
