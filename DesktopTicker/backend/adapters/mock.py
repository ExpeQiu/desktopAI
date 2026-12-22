from backend.adapters.base import ChatBackend


class MockBackend(ChatBackend):
    name = "mock"

    async def health(self) -> bool:
        return True

    async def chat(self, messages: list[dict], *, scene_id: str, conversation_id: str) -> str:
        last = next((m["content"] for m in reversed(messages) if m.get("role") == "user"), "")
        if scene_id == "quote":
            return "已为你刷新订阅行情，看头顶的卡片即可。"
        if scene_id == "remind":
            return f"提醒场景已就绪。你说：{last}"
        if scene_id == "briefing":
            return "早上好，简报已生成（Mock）。"
        if "你好" in last or "hello" in last.lower():
            return "你好，我是桌面数字人。点我可以聊天，头顶是行情，右键有菜单。"
        return f"（Mock）收到：{last}\n切换 STEWARD_BACKEND 可接到 OpenClaw / Hermes / LLM。"
