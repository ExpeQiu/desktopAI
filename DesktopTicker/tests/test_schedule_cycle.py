from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "app/renderer/desktop-ticker.html").read_text(encoding="utf-8")
JS = (ROOT / "app/renderer/desktop-ticker.js").read_text(encoding="utf-8")


def test_schedule_composer_can_set_cycle():
    assert 'id="schedule-every"' in HTML
    assert 'value="once"' in HTML
    assert 'value="day"' in HTML
    assert 'value="week"' in HTML
    assert 'value="month"' in HTML
    assert 'value="year"' in HTML
    assert 'value="hour"' in HTML
    assert 'value="half_hour"' in HTML
    assert "monthday" in JS
    assert "every === 'month'" in JS
    assert "every === 'year'" in JS
    assert "addRecurring" in JS
    assert "schedule-every" in JS
    assert "/recurring" in JS
