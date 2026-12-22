from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
from typing import Any

import httpx

from backend.config import settings
from backend.logger import get_logger
from backend.plugins.stock_holdings import load_stock_holdings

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
    digits = "".join(ch for ch in raw if ch.isdigit())
    code = digits or raw
    # 沪市股票 6、沪市基金/ETF 5、沪市 B 股 9；深市 0/1/2/3；其余按深市处理
    if code.startswith(("6", "5", "9")):
        return f"sh{code}"
    if code.startswith(("8", "4")):
        return f"bj{code}"
    return f"sz{code}"


def _stock_limit() -> int:
    return max(int(settings.quote_stocks_limit or 8), 1)


def _configured_stocks() -> list[dict[str, str]]:
    raw = (settings.quote_stocks or "").strip()
    if not raw:
        return []
    stocks: list[dict[str, str]] = []
    for item in raw.split(","):
        code = item.strip()
        if not code:
            continue
        symbol = _normalize_symbol(code)
        stocks.append({"symbol": symbol, "name": symbol, "code": code})
        if len(stocks) >= _stock_limit():
            break
    return stocks


async def _resolve_stocks() -> tuple[list[dict[str, str]], str]:
    source = (settings.quote_holdings_source or "stock").strip().lower()
    if source == "stock":
        try:
            holdings = await load_stock_holdings()
            stocks = []
            for item in holdings[: _stock_limit()]:
                symbol = _normalize_symbol(item["code"])
                stocks.append(
                    {
                        "symbol": symbol,
                        "name": item.get("name") or symbol,
                        "code": item["code"],
                    }
                )
            if stocks:
                return stocks, "stock"
            log.warning("holdings_empty_fallback_env", extra={"skill_name": "quote"})
        except Exception as exc:
            log.warning(
                "holdings_fallback_env",
                extra={"skill_name": "quote", "symbol": exc.__class__.__name__},
            )
    return _configured_stocks(), "env"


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


def _mock_stocks(stocks: list[dict[str, str]]) -> list[dict[str, Any]]:
    by_symbol = {item["symbol"]: dict(item) for item in MOCK_STOCKS}
    rows = []
    for index, stock in enumerate(stocks):
        item = by_symbol.get(stock["symbol"]) or dict(MOCK_STOCKS[index % len(MOCK_STOCKS)])
        item["symbol"] = stock["symbol"]
        item["name"] = stock.get("name") or item.get("name") or stock["symbol"]
        rows.append(item)
    return rows


def _live_quotes_enabled() -> bool:
    return (settings.quote_source or "mock").strip().lower() != "mock"


async def _load_stocks(stocks: list[dict[str, str]], live: bool) -> list[dict[str, Any]]:
    if not stocks:
        return []
    names = {item["symbol"]: item.get("name") or item["symbol"] for item in stocks}
    symbols = [item["symbol"] for item in stocks]
    if not live:
        return _mock_stocks(stocks)
    try:
        quotes = await fetch_tencent_many(symbols)
        by_symbol = {item["symbol"]: item for item in quotes}
        rows = []
        for symbol in symbols:
            quote = by_symbol.get(symbol)
            if quote:
                rows.append(
                    {
                        "symbol": quote["symbol"],
                        "name": names.get(symbol) or quote["name"],
                        "price": quote["price"],
                        "change": quote["change"],
                        "change_pct": quote["change_pct"],
                    }
                )
        return rows or _mock_stocks(stocks)
    except Exception as exc:
        log.warning("stock_fallback_mock", extra={"symbol": ",".join(symbols), "skill_name": "quote"})
        rows = _mock_stocks(stocks)
        for item in rows:
            item["source"] = f"mock-fallback:{exc.__class__.__name__}"
        return rows


async def get_quote(symbol: str | None = None) -> dict[str, Any]:
    symbol = symbol or settings.quote_symbol
    stocks, stocks_source = await _resolve_stocks()
    live = _live_quotes_enabled()
    if not live:
        quote = dict(MOCK_QUOTE)
        quote["title"] = settings.quote_title
        quote["status"] = _market_status()
        quote["interval_sec"] = settings.quote_interval_sec
        quote["stocks"] = await _load_stocks(stocks, live=False)
        quote["stocks_source"] = stocks_source
        log.info("quote_mock", extra={"symbol": quote["symbol"], "skill_name": "quote"})
        return quote
    try:
        quote = await fetch_tencent(symbol)
        quote["interval_sec"] = settings.quote_interval_sec
        quote["stocks"] = await _load_stocks(stocks, live=True)
        quote["stocks_source"] = stocks_source
        log.info("quote_live", extra={"symbol": quote["symbol"], "skill_name": "quote"})
        return quote
    except Exception as exc:
        log.warning("quote_fallback_mock", extra={"symbol": symbol})
        quote = dict(MOCK_QUOTE)
        quote["title"] = settings.quote_title
        quote["status"] = _market_status()
        quote["source"] = f"mock-fallback:{exc.__class__.__name__}"
        quote["interval_sec"] = settings.quote_interval_sec
        quote["stocks"] = await _load_stocks(stocks, live=False)
        quote["stocks_source"] = stocks_source
        return quote
