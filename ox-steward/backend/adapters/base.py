from __future__ import annotations

from abc import ABC, abstractmethod


class ChatBackend(ABC):
    name: str

    @abstractmethod
    async def health(self) -> bool:
        ...

    @abstractmethod
    async def chat(self, messages: list[dict], *, scene_id: str, conversation_id: str) -> str:
        ...
