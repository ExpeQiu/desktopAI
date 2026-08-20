from __future__ import annotations

import httpx

from backend.adapters.base import ChatBackend
from backend.config import settings
from backend.logger import get_logger

log = get_logger("ox-steward.hermes")


class HermesBackend(ChatBackend):
    name = "hermes"

    async def health(self) -> bool:
        url = settings.hermes_chat_api_url
        if not url:
            return False
        health_url = url.split("/api/")[0].rstrip("/") + "/health"
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                resp = await client.get(health_url)
                return resp.status_code < 500
        except Exception:
            return False

    async def chat(self, messages: list[dict], *, scene_id: str, conversation_id: str) -> str:
        headers = {"Content-Type": "application/json"}
        if settings.hermes_chat_api_key:
            headers["Authorization"] = f"Bearer {settings.hermes_chat_api_key}"
        payload = {
            "model": "hermes-agent",
            "messages": messages,
            "stream": False,
        }
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(settings.hermes_chat_api_url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        log.info("hermes_ok", extra={"scene_id": scene_id, "conversation_id": conversation_id, "backend": "hermes"})
        if isinstance(data, dict) and "choices" in data:
            return data["choices"][0]["message"]["content"].strip()
        if isinstance(data, dict) and "reply" in data:
            return str(data["reply"])
        return str(data)
