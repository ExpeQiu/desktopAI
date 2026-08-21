from __future__ import annotations

import uuid
from datetime import datetime, timezone

from backend.adapters.factory import get_backend, resolve_backend_name
from backend.config import settings
from backend.logger import get_logger
from backend.plugins import quotes, reminders
from backend.schemas.models import ChatRequest, ChatResponse
from backend.services.scene_contract import ensure_context, get_scene, infer_scene
from backend.tools import registry as tool_registry

log = get_logger("ox-steward.orchestrator")

_HISTORY: dict[str, list[dict]] = {}

SYSTEM_PROMPT = (
    "你是桌面悬浮助手「数字人」。回答简短、中文。"
    "可以帮忙看行情、记提醒、当 AI 管家。"
    "不要编造未提供的价格数字。"
)


def _history(conversation_id: str) -> list[dict]:
    return _HISTORY.setdefault(conversation_id, [{"role": "system", "content": SYSTEM_PROMPT}])


def _render(template: str, reply: str, extra: dict) -> str:
    if template == "quote_card":
        q = extra.get("quote") or {}
        return (
            f"{q.get('title', '行情')} {q.get('price')} "
            f"{q.get('change')} ({q.get('change_pct')}%) {q.get('status', '')}"
        ).strip()
    if template == "reminder_list":
        items = extra.get("reminders") or []
        if not items:
            return reply + "\n当前没有提醒。"
        lines = [reply, ""] + [f"- {i.get('due_at')} {i.get('title')}" for i in items]
        return "\n".join(lines)
    return reply


async def handle_chat(req: ChatRequest) -> ChatResponse:
    scene_id = infer_scene(req.user_message, req.scene_id)
    try:
        contract = get_scene(scene_id)
    except KeyError:
        raise KeyError(f"未知场景: {scene_id}")
    ensure_context(contract, req.context)

    conversation_id = req.conversation_id or uuid.uuid4().hex[:12]
    backend = get_backend()
    extra: dict = {}

    if scene_id == "quote":
        extra["quote"] = await quotes.get_quote(req.context.get("symbol"))
    if scene_id == "remind":
        extra["reminders"] = [item.model_dump() for item in reminders.list_reminders()]
        if "提醒我" in req.user_message or req.user_message.strip().startswith("提醒"):
            from backend.schemas.models import ReminderIn

            item = reminders.add_reminder(
                ReminderIn(title=req.user_message[:80], due_at=datetime.now(timezone.utc).isoformat())
            )
            extra["created"] = item.model_dump()
            extra["reminders"] = [r.model_dump() for r in reminders.list_reminders()]

    messages = _history(conversation_id)
    skill_hint = "、".join(contract.skill_names)
    rules = "；".join(contract.output_rules)
    user_content = (
        f"[scene={contract.scene_id} skills={skill_hint} rules={rules}]\n"
        f"{req.user_message}"
    )
    if resolve_backend_name() == "openclaw":
        user_content = (
            f"[from=ox-steward agent={settings.openclaw_agent_id}]\n"
            "请用简短中文回复，适合桌面气泡。\n"
            f"{user_content}"
        )
    messages.append({"role": "user", "content": user_content})
    raw_reply = await backend.chat(messages, scene_id=contract.scene_id, conversation_id=conversation_id)
    reply = _render(contract.output_template, raw_reply, extra)
    messages.append({"role": "assistant", "content": reply})

    log.info(
        "chat_ok",
        extra={
            "scene_id": contract.scene_id,
            "skill_names": contract.skill_names,
            "conversation_id": conversation_id,
            "backend": resolve_backend_name(),
            "agent_id": settings.openclaw_agent_id if resolve_backend_name() == "openclaw" else None,
        },
    )
    from backend.services import head as head_svc

    head_svc.record_notice("chat", "数字人", reply)
    return ChatResponse(
        conversation_id=conversation_id,
        scene_id=contract.scene_id,
        backend=resolve_backend_name(),
        skill_names=contract.skill_names,
        reply=reply,
        data=extra,
    )


async def run_named_tool(name: str, args: dict | None = None):
    return await tool_registry.run_tool(name, args)
