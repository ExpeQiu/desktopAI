from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
from typing import Any

import httpx

from backend.config import settings
from backend.logger import get_logger

log = get_logger("ox-steward.quotes")
CST = timezone(timedelta(hours=8))

MOCK_QUOTE = {
    "symbol": "mock-sim",
    "title": "仿真盘(模拟)奖励",
    "name": "仿真盘",
    "price": 3930.81,
    "change": -0.68,
    "change_pct": -0.02,
    "status": "开盘",
    "source": "mock",
}


def _market_status(now: datetime | None = None) -> str:
    now = now or datetime.now(CST)
    if now.weekday() >= 5:
        return "休市"
    t = now.time()
    if time(9, 30) <= t <= time(11, 30) or time(13, 0) <= t <= time(15, 0):
        return "开盘"
    return "收盘"


def _normalize_symbol(symbol: str) -> str:
    raw = symbol.strip().lower()
    if raw.startswith(("sh", "sz", "bj")):
        return raw
    if raw.startswith(("6", "9", "000")):
        return f"sh{raw}"
    return f"sz{raw}"


async def fetch_tencent(symbol: str) -> dict[str, Any]:
    code = _normalize_symbol(symbol)
    url = f"https://qt.gtimg.cn/q={code}"
    async with httpx.AsyncClient(timeout=8) as client:
        resp = await client.get(url, headers={"User-Agent": "ox-steward/0.1"})
        resp.raise_for_status()
        text = resp.content.decode("gbk", errors="replace")
    if "=" not in text or '"' not in text:
        raise RuntimeError("行情解析失败")
    vals = text.split('"')[1].split("~")
    price = float(vals[3] or 0)
    change = float(vals[31] or 0)
    change_pct = float(vals[32] or 0)
    return {
        "symbol": code,
        "title": vals[1] or settings.quote_title,
        "name": vals[1],
        "price": price,
        "change": change,
        "change_pct": change_pct,
        "status": _market_status(),
        "source": "tencent",
    }


async def get_quote(symbol: str | None = None) -> dict[str, Any]:
    symbol = symbol or settings.quote_symbol
    if settings.ai_mock_mode or settings.quote_source == "mock":
        quote = dict(MOCK_QUOTE)
        quote["title"] = settings.quote_title
        quote["status"] = _market_status()
        quote["interval_sec"] = settings.quote_interval_sec
        log.info("quote_mock", extra={"symbol": quote["symbol"], "skill_name": "quote"})
        return quote
    try:
        quote = await fetch_tencent(symbol)
        quote["interval_sec"] = settings.quote_interval_sec
        log.info("quote_live", extra={"symbol": quote["symbol"], "skill_name": "quote"})
        return quote
    except Exception as exc:
        log.warning("quote_fallback_mock", extra={"symbol": symbol})
        quote = dict(MOCK_QUOTE)
        quote["title"] = settings.quote_title
        quote["status"] = _market_status()
        quote["source"] = f"mock-fallback:{exc.__class__.__name__}"
        quote["interval_sec"] = settings.quote_interval_sec
        return quote
