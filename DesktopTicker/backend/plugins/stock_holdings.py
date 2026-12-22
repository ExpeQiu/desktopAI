"""从本机 stock 读取当前持仓名单。只取代码和名称，不取数量、市值或盈亏。"""

from __future__ import annotations

import time
from typing import Any

import httpx

from backend.config import settings
from backend.logger import get_logger

log = get_logger("desktopticker.holdings")

_cache: dict[str, Any] = {"at": 0.0, "items": None}


def reset_holdings_cache() -> None:
    _cache["at"] = 0.0
    _cache["items"] = None


def parse_holding_items(payload: dict[str, Any] | None) -> list[dict[str, str]]:
    items = (payload or {}).get("items") or []
    holdings: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        tags = item.get("tags") or {}
        if not tags.get("holding"):
            continue
        code = str(item.get("code") or "").strip()
        if not code or code in seen:
            continue
        seen.add(code)
        name = str(item.get("name") or code).strip() or code
        holdings.append({"code": code, "name": name})
    return holdings


async def fetch_stock_holdings() -> list[dict[str, str]]:
    base = (settings.stock_base_url or "").strip().rstrip("/")
    if not base:
        raise RuntimeError("未配置 STOCK_BASE_URL")
    url = f"{base}/api/instruments/index"
    async with httpx.AsyncClient(timeout=3) as client:
        resp = await client.get(url, headers={"User-Agent": "desktopticker/0.1"})
        resp.raise_for_status()
        payload = resp.json()
    holdings = parse_holding_items(payload if isinstance(payload, dict) else None)
    log.info(
        "holdings_loaded",
        extra={"skill_name": "quote", "symbol": ",".join(item["code"] for item in holdings)},
    )
    return holdings


async def load_stock_holdings() -> list[dict[str, str]]:
    now = time.monotonic()
    cached = _cache.get("items")
    ttl = max(int(settings.quote_holdings_cache_sec or 0), 0)
    if cached is not None and ttl and (now - float(_cache.get("at") or 0)) < ttl:
        return list(cached)
    holdings = await fetch_stock_holdings()
    _cache["at"] = now
    _cache["items"] = holdings
    return list(holdings)
