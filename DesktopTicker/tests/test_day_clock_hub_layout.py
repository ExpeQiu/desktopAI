from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "app/renderer/desktop-ticker.css").read_text(encoding="utf-8")


def hub_item_rule():
    start = CSS.find(".day-timeline .clock-hub-item")
    assert start >= 0
    return CSS[start:start + 900]


def test_hub_item_text_is_centered_and_larger():
    rule = hub_item_rule()
    assert "text-align:center" in rule
    assert ".clock-hub-item .schedule-time{font-size:13px" in CSS or ".clock-hub-item .schedule-time{font-size:14px" in CSS
    assert ".clock-hub-item strong{" in CSS
    assert "font-size:15px" in CSS[CSS.find(".clock-hub-item strong{"):CSS.find(".clock-hub-item strong{") + 180]


def test_hub_complete_button_sits_centered_below_item():
    rule = hub_item_rule()
    assert "grid-template-columns:minmax(0,1fr) auto" not in rule
    assert "grid-template-columns:1fr" in rule
    assert "justify-items:center" in rule
    complete = CSS[CSS.find(".clock-hub-item .schedule-complete{"):CSS.find(".clock-hub-item .schedule-complete{") + 160]
    assert "justify-self:center" in complete or "margin:0 auto" in complete
