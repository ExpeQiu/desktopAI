from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "app/renderer/desktop-ticker.css").read_text(encoding="utf-8")
JS = (ROOT / "app/renderer/desktop-ticker.js").read_text(encoding="utf-8")


def test_day_clock_svg_fills_day_clock():
    assert ".day-clock{position:relative;display:block;width:100%" in CSS
    assert "grid-template-columns:minmax(0,1fr) 50% minmax(0,1fr)" not in CSS
    assert ".day-clock svg{display:block;width:100%" in CSS


def test_day_clock_shows_reminders_in_hub():
    assert "clock-hub-panel" in JS
    assert "clock-hub-panel" in CSS
    assert "renderClockSide(" not in JS
    assert "CLOCK_COLORS[hour % CLOCK_COLORS.length]" in JS
