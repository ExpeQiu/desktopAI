from __future__ import annotations

import httpx

from backend.adapters.base import ChatBackend
from backend.config import settings
from backend.logger import get_logger

log = get_logger("ox-steward.openclaw")


class OpenClawBackend(ChatBackend):
    name = "openclaw"

    def _url(self) -> str:
        return settings.openclaw_gateway_url.rstrip("/") + settings.openclaw_chat_path

    async def health(self) -> bool:
        base = settings.openclaw_gateway_url.rstrip("/")
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                resp = await client.get(base + "/health")
                return resp.status_code < 500
        except Exception:
            return False

    async def chat(self, messages: list[dict], *, scene_id: str, conversation_id: str) -> str:
        headers = {"Content-Type": "application/json"}
        if settings.openclaw_gateway_token:
            headers["Authorization"] = f"Bearer {settings.openclaw_gateway_token}"
        payload = {
            "model": "openclaw",
            "messages": messages,
            "stream": False,
        }
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(self._url(), headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        log.info(
            "openclaw_ok",
            extra={"scene_id": scene_id, "conversation_id": conversation_id, "backend": "openclaw"},
        )
        if isinstance(data, dict) and "choices" in data:
            return data["choices"][0]["message"]["content"].strip()
        if isinstance(data, dict) and data.get("content"):
            return str(data["content"])
        return str(data)
