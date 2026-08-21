from fastapi import APIRouter

from backend.adapters.factory import resolve_backend_name
from backend.config import settings
from backend.services.scene_contract import load_scenes

router = APIRouter()


@router.get("/health")
async def health():
    try:
        scenes = list(load_scenes().keys())
    except Exception:
        scenes = []
    return {
        "ok": True,
        "service": "ox-steward",
        "app_version": "0.1.1",
        "backend": resolve_backend_name(),
        "ai_mock_mode": settings.ai_mock_mode,
        "openclaw_agent_id": settings.openclaw_agent_id,
        "scenes": scenes,
    }
