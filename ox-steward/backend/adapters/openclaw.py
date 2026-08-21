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

    def _headers(self) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "x-openclaw-agent-id": settings.openclaw_agent_id,
        }
        if settings.openclaw_gateway_token:
            headers["Authorization"] = f"Bearer {settings.openclaw_gateway_token}"
        return headers

    async def health(self) -> bool:
        base = settings.openclaw_gateway_url.rstrip("/")
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                resp = await client.get(base + "/v1/models", headers=self._headers())
                if resp.status_code >= 400:
                    return False
                data = resp.json()
            ids = {item.get("id") for item in data.get("data", [])} if isinstance(data, dict) else set()
            return bool(
                settings.openclaw_model in ids
                or f"openclaw/{settings.openclaw_agent_id}" in ids
                or "openclaw" in ids
            )
        except Exception:
            return False

    async def chat(self, messages: list[dict], *, scene_id: str, conversation_id: str) -> str:
        last_user = next((m.get("content") for m in reversed(messages) if m.get("role") == "user"), "")
        payload = {
            "model": settings.openclaw_model or f"openclaw/{settings.openclaw_agent_id}",
            "user": f"ox-steward:{conversation_id}",
            "messages": [{"role": "user", "content": str(last_user)}],
            "stream": False,
        }
        headers = self._headers()
        headers["x-openclaw-session-key"] = f"ox-steward-{conversation_id}"
        timeout = settings.openclaw_timeout_sec or 180
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(self._url(), headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
        except Exception as exc:
            log.error(
                "openclaw_fail",
                extra={
                    "scene_id": scene_id,
                    "conversation_id": conversation_id,
                    "backend": "openclaw",
                    "agent_id": settings.openclaw_agent_id,
                },
            )
            raise RuntimeError(f"OpenClaw({settings.openclaw_agent_id}) 调用失败: {exc}") from exc
        log.info(
            "openclaw_ok",
            extra={
                "scene_id": scene_id,
                "conversation_id": conversation_id,
                "backend": "openclaw",
                "agent_id": settings.openclaw_agent_id,
            },
        )
        if isinstance(data, dict) and data.get("choices"):
            content = data["choices"][0].get("message", {}).get("content") or ""
            return str(content).strip()
        if isinstance(data, dict) and data.get("content"):
            return str(data["content"]).strip()
        return str(data)
