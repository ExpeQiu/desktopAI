from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "app/renderer/desktop-ticker.html").read_text(encoding="utf-8")
JS = (ROOT / "app/renderer/desktop-ticker.js").read_text(encoding="utf-8")


def test_complete_button_sits_right_of_later():
    later = HTML.find('data-action="dismiss-bubble"')
    done = HTML.find('data-action="complete-bubble"')
    assert later >= 0
    assert done > later
    assert 'data-bubble-id="daily-report"' in HTML
    assert "bubble-done" in HTML


def test_complete_hides_bubble_for_the_current_day():
    start = JS.find("function bubbleCycleKey")
    assert start >= 0
    assert "todayIso()" in JS[start:start + 180]
    assert "complete-bubble" in JS
    assert "desktopticker.completedBubbles" in JS
    assert "applyBubbleCycle()" in JS
