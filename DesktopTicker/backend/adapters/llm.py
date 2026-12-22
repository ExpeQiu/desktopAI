from __future__ import annotations

import httpx

from backend.adapters.base import ChatBackend
from backend.config import settings
from backend.logger import get_logger

log = get_logger("ox-steward.llm")


class LlmBackend(ChatBackend):
    name = "llm"

    async def health(self) -> bool:
        return bool(settings.llm_api_key)

    async def chat(self, messages: list[dict], *, scene_id: str, conversation_id: str) -> str:
        if not settings.llm_api_key:
            raise RuntimeError("未配置 LLM_API_KEY")
        url = settings.llm_base_url.rstrip("/") + "/chat/completions"
        headers = {
            "Authorization": f"Bearer {settings.llm_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": settings.llm_model,
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 400,
        }
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        text = data["choices"][0]["message"]["content"].strip()
        log.info("llm_ok", extra={"scene_id": scene_id, "conversation_id": conversation_id, "backend": "llm"})
        return text
