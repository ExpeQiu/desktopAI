from fastapi import APIRouter, HTTPException, Query

from backend.adapters.factory import get_backend, resolve_backend_name
from backend.config import DATA_DIR, settings
from backend.logger import get_logger
from backend.plugins import reminders, recurring
from backend.schemas.models import RuntimePatch
from backend.services import logs_tail, runtime, skills_index
from backend.services.scene_contract import load_scenes
from backend.store import status as store_status
from backend.ticker import reminders_count as ticker_reminders_count
from backend.tools.registry import list_tools

router = APIRouter(prefix="/api/v1/maintain")
log = get_logger("ox-steward.maintain")


@router.get("/status")
async def maintain_status():
    backend_name = resolve_backend_name()
    adapter_ok = False
    try:
        adapter_ok = await get_backend().health()
    except Exception:
        adapter_ok = False
    scenes = [c.model_dump() for c in load_scenes().values()]
    payload = {
        "ok": True,
        "service": "ox-steward",
        "data_dir": str(DATA_DIR),
        "store": store_status().get("store"),
        "store_ok": store_status().get("store_ok"),
        "backend": backend_name,
        "backend_configured": settings.steward_backend,
        "openclaw_agent_id": settings.openclaw_agent_id,
        "adapter_ok": adapter_ok,
        "ai_mock_mode": settings.ai_mock_mode,
        "host": settings.host,
        "port": settings.port,
        "quote_source": settings.quote_source,
        "quote_symbol": settings.quote_symbol,
        "quote_title": settings.quote_title,
        "scenes": scenes,
        "skills": skills_index.list_skills(),
        "tools": list_tools(),
        "avatars": runtime.list_avatars(),
        "runtime": runtime.load().model_dump(),
        "reminders_count": (
            count if (count := await ticker_reminders_count()) is not None else len(reminders.list_reminders())
        ),
        "backends_available": ["mock", "llm", "hermes", "openclaw", "agentcenter"],
    }
    log.info(
        "maintain_status",
        extra={"panel": "maintain", "backend": backend_name, "run_id": "maintain"},
    )
    return payload


@router.get("/runtime")
async def get_runtime():
    return runtime.load().model_dump()


@router.patch("/runtime")
async def patch_runtime(payload: RuntimePatch):
    try:
        prefs = runtime.patch(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if payload.water_remind is not None:
        recurring.set_enabled(recurring.WATER_ID, payload.water_remind)
    log.info(
        "maintain_runtime_patch",
        extra={"panel": "maintain", "run_id": "runtime", "skill_name": "maintain"},
    )
    return prefs.model_dump()


@router.get("/logs")
async def maintain_logs(limit: int = Query(default=80, ge=1, le=300)):
    rows = logs_tail.tail_logs(limit)
    log.info(
        "maintain_logs",
        extra={"panel": "maintain", "run_id": "logs", "skill_name": "maintain"},
    )
    return {"ok": True, "count": len(rows), "items": rows}


@router.get("/skills")
async def maintain_skills():
    return skills_index.list_skills()
