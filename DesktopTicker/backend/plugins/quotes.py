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

MOCK_STOCKS = [
    {"symbol": "sh600519", "name": "贵州茅台", "price": 1688.00, "change": 12.50, "change_pct": 0.75},
    {"symbol": "sz300750", "name": "宁德时代", "price": 210.36, "change": -1.82, "change_pct": -0.86},
    {"symbol": "sh600036", "name": "招商银行", "price": 36.42, "change": 0.18, "change_pct": 0.50},
]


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


def _stock_symbols() -> list[str]:
    raw = (settings.quote_stocks or "").strip()
    if not raw:
        return []
    symbols: list[str] = []
    for item in raw.split(","):
        code = item.strip()
        if code:
            symbols.append(_normalize_symbol(code))
    return symbols[:3]


def _parse_tencent_payload(text: str, fallback_symbol: str) -> dict[str, Any]:
    if "=" not in text or '"' not in text:
        raise RuntimeError("行情解析失败")
    vals = text.split('"')[1].split("~")
    price = float(vals[3] or 0)
    change = float(vals[31] or 0)
    change_pct = float(vals[32] or 0)
    return {
        "symbol": fallback_symbol,
        "title": vals[1] or settings.quote_title,
        "name": vals[1],
        "price": price,
        "change": change,
        "change_pct": change_pct,
        "status": _market_status(),
        "source": "tencent",
    }


async def fetch_tencent(symbol: str) -> dict[str, Any]:
    quotes = await fetch_tencent_many([symbol])
    if not quotes:
        raise RuntimeError("行情解析失败")
    return quotes[0]


async def fetch_tencent_many(symbols: list[str]) -> list[dict[str, Any]]:
    codes = [_normalize_symbol(symbol) for symbol in symbols if symbol]
    if not codes:
        return []
    url = f"https://qt.gtimg.cn/q={','.join(codes)}"
    async with httpx.AsyncClient(timeout=8) as client:
        resp = await client.get(url, headers={"User-Agent": "ox-steward/0.1"})
        resp.raise_for_status()
        text = resp.content.decode("gbk", errors="replace")
    parsed: dict[str, dict[str, Any]] = {}
    for line in text.splitlines():
        if "=" not in line or '"' not in line:
            continue
        key = line.split("=", 1)[0].strip()
        code = key[2:] if key.startswith("v_") else key
        parsed[code] = _parse_tencent_payload(line, code)
    quotes = []
    for code in codes:
        quote = parsed.get(code)
        if quote:
            quotes.append(quote)
    if not quotes:
        raise RuntimeError("行情解析失败")
    return quotes


def _mock_stocks(symbols: list[str]) -> list[dict[str, Any]]:
    by_symbol = {item["symbol"]: dict(item) for item in MOCK_STOCKS}
    stocks = []
    for index, symbol in enumerate(symbols):
        item = by_symbol.get(symbol) or dict(MOCK_STOCKS[index % len(MOCK_STOCKS)])
        item["symbol"] = symbol
        stocks.append(item)
    return stocks


async def _load_stocks(symbols: list[str], live: bool) -> list[dict[str, Any]]:
    if not symbols:
        return []
    if not live:
        return _mock_stocks(symbols)
    try:
        quotes = await fetch_tencent_many(symbols)
        by_symbol = {item["symbol"]: item for item in quotes}
        stocks = []
        for symbol in symbols:
            quote = by_symbol.get(symbol)
            if quote:
                stocks.append(
                    {
                        "symbol": quote["symbol"],
                        "name": quote["name"],
                        "price": quote["price"],
                        "change": quote["change"],
                        "change_pct": quote["change_pct"],
                    }
                )
        return stocks or _mock_stocks(symbols)
    except Exception as exc:
        log.warning("stock_fallback_mock", extra={"symbol": ",".join(symbols), "skill_name": "quote"})
        stocks = _mock_stocks(symbols)
        for item in stocks:
            item["source"] = f"mock-fallback:{exc.__class__.__name__}"
        return stocks


async def get_quote(symbol: str | None = None) -> dict[str, Any]:
    symbol = symbol or settings.quote_symbol
    stock_symbols = _stock_symbols()
    live = not (settings.ai_mock_mode or settings.quote_source == "mock")
    if not live:
        quote = dict(MOCK_QUOTE)
        quote["title"] = settings.quote_title
        quote["status"] = _market_status()
        quote["interval_sec"] = settings.quote_interval_sec
        quote["stocks"] = await _load_stocks(stock_symbols, live=False)
        log.info("quote_mock", extra={"symbol": quote["symbol"], "skill_name": "quote"})
        return quote
    try:
        quote = await fetch_tencent(symbol)
        quote["interval_sec"] = settings.quote_interval_sec
        quote["stocks"] = await _load_stocks(stock_symbols, live=True)
        log.info("quote_live", extra={"symbol": quote["symbol"], "skill_name": "quote"})
        return quote
    except Exception as exc:
        log.warning("quote_fallback_mock", extra={"symbol": symbol})
        quote = dict(MOCK_QUOTE)
        quote["title"] = settings.quote_title
        quote["status"] = _market_status()
        quote["source"] = f"mock-fallback:{exc.__class__.__name__}"
        quote["interval_sec"] = settings.quote_interval_sec
        quote["stocks"] = await _load_stocks(stock_symbols, live=False)
        return quote
