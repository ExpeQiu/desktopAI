from __future__ import annotations

from backend.config import ROOT

SKILLS_DIR = ROOT / "skills"


def list_skills() -> list[dict]:
    items: list[dict] = []
    if not SKILLS_DIR.exists():
        return items
    for path in sorted(SKILLS_DIR.glob("*/SKILL.md")):
        if path.parent.name.startswith("._"):
            continue
        text = path.read_text(encoding="utf-8").strip()
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        title = lines[0].lstrip("# ").strip() if lines else path.parent.name
        summary = next((line for line in lines[1:] if not line.startswith("#")), "")
        items.append(
            {
                "name": path.parent.name,
                "title": title,
                "summary": summary[:160],
            }
        )
    return items
