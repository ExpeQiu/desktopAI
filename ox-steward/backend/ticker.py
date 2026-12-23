"""把行情、日程、提醒、记事转到本项目 DesktopTicker。"""

from __future__ import annotations

import os

import httpx
from fastapi import Request, Response

from backend.logger import get_logger

log = get_logger("ox-steward.ticker")

DEFAULT_TICKER_URL = "http://127.0.0.1:8768"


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


async def reminders_count() -> int | None:
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            resp = await client.get(f"{ticker_url()}/api/v1/reminders")
        if resp.status_code != 200:
            return None
        data = resp.json()
        return len(data) if isinstance(data, list) else None
    except Exception:
        return None
