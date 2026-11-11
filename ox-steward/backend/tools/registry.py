from __future__ import annotations

import os
from pathlib import Path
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



# diagram-design skill 路径（开发环境 + 打包环境 + 环境变量覆盖）
DIAGRAM_SKILL_PATHS = [
    os.environ.get("OX_DIAGRAM_SKILL_PATH"),
    "/Volumes/Lexar/git/10 baseTools/Uptoshow/upSkill/diagram-design",
]


def find_diagram_skill() -> Path | None:
    for p in DIAGRAM_SKILL_PATHS:
        if p and Path(p).is_dir() and (Path(p) / "SKILL.md").is_file():
            return Path(p)
    return None


async def tool_diagram_design(args: dict) -> Any:
    """通过 diagram-design skill 生成图表（返回 SKILL 指令 + references，调用方用 LLM 渲染）。"""
    diagram_type = (args.get("type") or "").lower().strip()
    description = (args.get("description") or "").strip()
    style = (args.get("style") or "default").strip()
    fmt = (args.get("format") or "html").strip()

    skill_path = find_diagram_skill()
    if not skill_path:
        return {
            "error": "diagram-design skill not found",
            "searched": [p for p in DIAGRAM_SKILL_PATHS if p],
            "hint": "set OX_DIAGRAM_SKILL_PATH 或安装在 /Volumes/Lexar/git/10 baseTools/Uptoshow/upSkill/diagram-design",
        }

    skill_md = (skill_path / "SKILL.md").read_text(encoding="utf-8")
    refs_dir = skill_path / "references"
    available_refs = sorted([f.name for f in refs_dir.iterdir() if f.is_file()]) if refs_dir.is_dir() else []

    return {
        "skill": "diagram-design",
        "version": "2.6",
        "source": str(skill_path),
        "type": diagram_type,
        "description": description,
        "style": style,
        "format": fmt,
        "skill_md_excerpt": skill_md[:3000],
        "available_references": available_refs,
        "supported_types": [
            "architecture", "flowchart", "sequence", "state-machine",
            "er", "timeline", "swimlane", "quadrant", "radar",
            "loop", "tree", "org-chart", "layer-stack", "venn",
            "pyramid", "gantt", "sankey", "fishbone", "wardley-map",
            "kanban", "user-journey", "deployment", "uml-class",
            "story-map", "database-schema",
        ],
        "instructions": f"使用 diagram-design skill 绘制 {diagram_type}。内容: {description}。样式: {style}。输出格式: {fmt}。从 {refs_dir} 加载对应类型的 layout reference。",
    }



REGISTRY: dict[str, ToolFn] = {
    "get_quote": tool_get_quote,
    "list_reminders": tool_list_reminders,
    "add_reminder": tool_add_reminder,
    "diagram_design": tool_diagram_design,
}


def list_tools() -> list[str]:
    return sorted(REGISTRY.keys())


async def run_tool(name: str, args: dict | None = None) -> Any:
    if name not in REGISTRY:
        raise KeyError(name)
    return await REGISTRY[name](args or {})
