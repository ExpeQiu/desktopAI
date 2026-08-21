from __future__ import annotations

import json
import re
from pathlib import Path

from backend.config import DATA_DIR, ROOT
from backend.logger import get_logger
from backend.schemas.models import POSE_ACTIONS, RuntimePatch, RuntimePrefs

log = get_logger("ox-steward.runtime")
DATA_PATH = DATA_DIR / "data" / "runtime.json"
ASSETS_DIR = ROOT / "overlay" / "renderer" / "assets"
ALLOWED_EXT = {".png", ".webp", ".gif"}
POSE_VARIANT_RE = re.compile(
    r"-(?:walk-\d+|front|turn|sit|handstand|sleep|flip-\d+)\.(?:png|webp|gif)$",
    re.I,
)


def list_avatars() -> list[str]:
    if not ASSETS_DIR.exists():
        return []
    names = []
    for path in sorted(ASSETS_DIR.iterdir()):
        if path.name.startswith("._"):
            continue
        if POSE_VARIANT_RE.search(path.name):
            continue
        if path.suffix.lower() in ALLOWED_EXT and path.is_file():
            names.append(path.name)
    return names


def _validate_avatar(name: str) -> str:
    file_name = Path(name).name
    if file_name not in list_avatars():
        raise ValueError(f"未知形象: {file_name}")
    return file_name


def load() -> RuntimePrefs:
    if not DATA_PATH.exists():
        return RuntimePrefs()
    try:
        raw = json.loads(DATA_PATH.read_text(encoding="utf-8"))
        prefs = RuntimePrefs.model_validate(raw)
    except Exception:
        log.warning("runtime_corrupt", extra={"run_id": "runtime"})
        return RuntimePrefs()
    avatars = list_avatars()
    if avatars and prefs.avatar_file not in avatars:
        prefs.avatar_file = avatars[0]
    return prefs


def save(prefs: RuntimePrefs) -> RuntimePrefs:
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    DATA_PATH.write_text(
        json.dumps(prefs.model_dump(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    log.info(
        "runtime_saved",
        extra={
            "run_id": "runtime",
            "panel": "maintain",
            "skill_name": "maintain",
            "pose_action": prefs.pose_action,
        },
    )
    return prefs


def patch(payload: RuntimePatch) -> RuntimePrefs:
    current = load().model_dump()
    updates = payload.model_dump(exclude_none=True)
    if "avatar_file" in updates:
        updates["avatar_file"] = _validate_avatar(updates["avatar_file"])
    if "pose_action" in updates:
        if updates["pose_action"] not in POSE_ACTIONS:
            raise ValueError(f"未知姿态: {updates['pose_action']}")
        updates["walk_wanted"] = updates["pose_action"] == "walk"
    elif "walk_wanted" in updates:
        if updates["walk_wanted"]:
            updates["pose_action"] = "walk"
        elif current.get("pose_action") == "walk":
            updates["pose_action"] = "idle"
    current.update(updates)
    return save(RuntimePrefs.model_validate(current))
