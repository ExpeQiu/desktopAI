from __future__ import annotations

import yaml

from backend.config import ROOT
from backend.schemas.models import SceneContract

SCENES_DIR = ROOT / "scenes"


class MissingContextError(ValueError):
    def __init__(self, missing: list[str], scene_id: str):
        self.missing = missing
        self.scene_id = scene_id
        super().__init__(f"场景 {scene_id} 缺少上下文: {', '.join(missing)}")


def load_scenes() -> dict[str, SceneContract]:
    scenes: dict[str, SceneContract] = {}
    if not SCENES_DIR.exists():
        return scenes
    for path in sorted(SCENES_DIR.glob("*.yaml")):
        if path.name.startswith("._"):
            continue
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        contract = SceneContract.model_validate(raw)
        scenes[contract.scene_id] = contract
    return scenes


def get_scene(scene_id: str) -> SceneContract:
    scenes = load_scenes()
    if scene_id not in scenes:
        raise KeyError(scene_id)
    return scenes[scene_id]


def ensure_context(contract: SceneContract, context: dict) -> None:
    missing = [key for key in contract.required_context if not context.get(key)]
    if missing:
        raise MissingContextError(missing, contract.scene_id)


def infer_scene(user_message: str, requested: str) -> str:
    if requested and requested != "auto":
        return requested
    text = user_message.lower()
    quote_keys = ("行情", "指数", "股票", "上证", "沪深", "quote", "涨跌")
    remind_keys = ("提醒", "日历", "日程", "闹钟", "remind")
    if any(k in text for k in quote_keys):
        return "quote"
    if any(k in text for k in remind_keys):
        return "remind"
    return "steward"
