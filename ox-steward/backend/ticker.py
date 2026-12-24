"""把行情、日程、提醒、记事转到本项目 DesktopTicker。

`forward()` 供 `routes/ticker_proxy.py` 透传维护面板请求；
下面的一组 `async` 函数是数字人内核读取业务数据的唯一入口，
DesktopTicker 不可用时统一返回 None，由调用方降级。
"""

from __future__ import annotations

import os
from typing import Any

import httpx
from fastapi import Request, Response

from backend.logger import get_logger

log = get_logger("ox-steward.ticker")

DEFAULT_TICKER_URL = "http://127.0.0.1:8768"
CLIENT_TIMEOUT = 5.0
WATER_ID = "water"


def ticker_url() -> str:
    return (os.environ.get("TICKER_URL") or DEFAULT_TICKER_URL).rstrip("/")


async def forward(request: Request) -> Response:
    target = f"{ticker_url()}{request.url.path}"
    if request.url.query:
        target = f"{target}?{request.url.query}"
    body = await request.body()
    headers = {
        key: value
        for key, value in request.headers.items()
        if key.lower() not in {"host", "content-length"}
    }
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.request(request.method, target, content=body, headers=headers)
    except httpx.RequestError as exc:
        log.error(
            "ticker_proxy_fail: %s",
            exc,
            extra={"run_id": "ticker", "skill_name": "maintain", "tool_name": request.url.path},
        )
        return Response(
            content='{"detail":"DesktopTicker 未启动"}',
            status_code=502,
            media_type="application/json",
        )
    return Response(
        content=resp.content,
        status_code=resp.status_code,
        media_type=resp.headers.get("content-type"),
    )


async def _json(method: str, path: str, *, json_body: dict | None = None, params: dict | None = None) -> Any | None:
    """请求 DesktopTicker；失败返回 None，不抛异常。"""
    url = f"{ticker_url()}{path}"
    try:
        async with httpx.AsyncClient(timeout=CLIENT_TIMEOUT) as client:
            resp = await client.request(method, url, json=json_body, params=params)
    except httpx.RequestError as exc:
        log.error(
            "ticker_client_fail: %s",
            exc,
            extra={"run_id": "ticker", "skill_name": "ticker", "tool_name": path},
        )
        return None
    if resp.status_code >= 400:
        log.warning(
            "ticker_client_status: %s",
            resp.status_code,
            extra={"run_id": "ticker", "skill_name": "ticker", "tool_name": path},
        )
        return None
    try:
        return resp.json()
    except ValueError:
        log.warning(
            "ticker_client_bad_json",
            extra={"run_id": "ticker", "skill_name": "ticker", "tool_name": path},
        )
        return None


async def _json_list(path: str) -> list[dict] | None:
    data = await _json("GET", path)
    return data if isinstance(data, list) else None


async def list_reminders() -> list[dict] | None:
    """未完成的提醒；DesktopTicker 不可用时返回 None。"""
    return await _json_list("/api/v1/reminders")


async def add_reminder(title: str, due_at: str, note: str = "") -> dict | None:
    return await _json("POST", "/api/v1/reminders", json_body={"title": title, "due_at": due_at, "note": note})


async def complete_reminder(reminder_id: str) -> bool:
    return await _json("POST", f"/api/v1/reminders/{reminder_id}/complete") is not None


async def list_recurring() -> list[dict] | None:
    """周期提醒（含内置半点喝水）；DesktopTicker 不可用时返回 None。"""
    return await _json_list("/api/v1/recurring")


async def list_recurring_due(now: str | None = None) -> list[dict] | None:
    """当前时刻到期的周期提醒，每项带 slot；是否到期由 DesktopTicker 判定。"""
    params = {"now": now} if now else None
    data = await _json("GET", "/api/v1/recurring/due", params=params)
    return data if isinstance(data, list) else None


async def add_recurring(payload: dict) -> dict | None:
    return await _json("POST", "/api/v1/recurring", json_body=payload)


async def patch_recurring(item_id: str, updates: dict) -> dict | None:
    return await _json("PATCH", f"/api/v1/recurring/{item_id}", json_body=updates)


async def get_quote(symbol: str | None = None) -> dict | None:
    params = {"symbol": symbol} if symbol else None
    data = await _json("GET", "/api/v1/quotes", params=params)
    return data if isinstance(data, dict) else None


async def reminders_count() -> int | None:
    items = await list_reminders()
    return None if items is None else len(items)
