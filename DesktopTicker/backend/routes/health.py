from fastapi import APIRouter

from backend.adapters.factory import resolve_backend_name
from backend.config import settings
from backend.services.scene_contract import load_scenes
from backend.store import status as store_status

router = APIRouter()


@router.get("/health")
async def health():
    try:
        scenes = list(load_scenes().keys())
    except Exception:
        scenes = []
    store = store_status()
    return {
        "ok": True,
        "service": "desktopticker",
        "app_version": "0.1.0",
        "backend": resolve_backend_name(),
        "ai_mock_mode": settings.ai_mock_mode,
        "openclaw_agent_id": settings.openclaw_agent_id,
        "store": store.get("store"),
        "store_ok": store.get("store_ok"),
        "sqlite_path": store.get("sqlite_path"),
        "sqlite_dump": store.get("sqlite_dump"),
        "scenes": scenes,
    }
