import math
import re
from pathlib import Path

JS = (Path(__file__).resolve().parents[1] / "app/renderer/desktop-ticker.js").read_text(encoding="utf-8")


def hour_angle_fn():
    match = re.search(
        r"function hourAngle\(hour, minute = 0\) \{\n  return ([^\n]+)\n\}",
        JS,
    )
    assert match, "hourAngle 未找到"
    expr = match.group(1)

    def hour_angle(hour, minute=0):
        return eval(expr, {"__builtins__": {}}, {"hour": hour, "minute": minute})

    return hour_angle


def polar_xy(deg):
    rad = deg * math.pi / 180
    return math.cos(rad), math.sin(rad)


def test_day_clock_midnight_at_top_hours_increase_clockwise():
    hour_angle = hour_angle_fn()
    x0, y0 = polar_xy(hour_angle(0))
    x6, y6 = polar_xy(hour_angle(6))
    x9, y9 = polar_xy(hour_angle(9))
    x12, y12 = polar_xy(hour_angle(12))
    x13, y13 = polar_xy(hour_angle(13))
    x18, y18 = polar_xy(hour_angle(18))
    x1, y1 = polar_xy(hour_angle(1))

    assert y0 < -0.9 and abs(x0) < 0.1, "0 点应在顶部"
    assert x6 > 0.9 and abs(y6) < 0.1, "6 点应在右侧"
    assert y12 > 0.9 and abs(x12) < 0.1, "12 点应在底部"
    assert x18 < -0.9 and abs(y18) < 0.1, "18 点应在左侧"
    assert x1 > 0 and y1 < 0, "1 点应在右上，小时顺时针增加"
    assert x13 < 0 and y13 > 0, "13 点应在左下"
    assert x9 > 0 and y9 > 0, "9 点应在右下"


def test_day_clock_wedge_sweeps_clockwise():
    assert "A ${CLOCK_OUTER} ${CLOCK_OUTER} 0 0 1 ${x2} ${y2}" in JS
    assert "A ${CLOCK_INNER} ${CLOCK_INNER} 0 0 0 ${x4} ${y4}" in JS
