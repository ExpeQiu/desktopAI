from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "app/renderer/desktop-ticker.css").read_text(encoding="utf-8")
JS = (ROOT / "app/renderer/desktop-ticker.js").read_text(encoding="utf-8")


def test_hub_reminder_has_no_card_frame():
    assert "clock-hub-fill" in JS
    assert "clock-hub-fill" in CSS
    assert "border:1px solid rgba(43,51,54,.18)" not in CSS
    assert "article.style.background = clockEventColor(event)" not in JS


def test_inner_circle_uses_event_highlight():
    assert "clock-hub-fill" in JS
    assert "hubColor" in JS
