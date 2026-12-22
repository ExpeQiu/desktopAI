from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "app/renderer/desktop-ticker.css").read_text(encoding="utf-8")


def test_day_clock_svg_fills_container():
    assert ".day-clock{position:relative;display:block;width:100%" in CSS
    assert ".day-clock svg{display:block;width:100%" in CSS
