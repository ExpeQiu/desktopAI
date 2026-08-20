from __future__ import annotations

from typing import Any, Callable, Awaitable

from backend.plugins import quotes, reminders
from backend.schemas.models import ReminderIn

ToolFn = Callable[[dict], Awaitable[Any]]


async def tool_get_quote(args: dict) -> Any:
    return await quotes.get_quote(args.get("symbol"))


async def tool_list_reminders(_args: dict) -> Any:
    return [item.model_dump() for item in reminders.list_reminders()]


async def tool_add_reminder(args: dict) -> Any:
    payload = ReminderIn(
        title=args.get("title") or "提醒",
        due_at=args.get("due_at") or "",
        note=args.get("note") or "",
    )
    return reminders.add_reminder(payload).model_dump()


REGISTRY: dict[str, ToolFn] = {
    "get_quote": tool_get_quote,
    "list_reminders": tool_list_reminders,
    "add_reminder": tool_add_reminder,
}


def list_tools() -> list[str]:
    return sorted(REGISTRY.keys())


async def run_tool(name: str, args: dict | None = None) -> Any:
    if name not in REGISTRY:
        raise KeyError(name)
    return await REGISTRY[name](args or {})
