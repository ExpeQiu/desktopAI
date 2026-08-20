from fastapi import APIRouter, HTTPException

from backend.schemas.models import ChatRequest
from backend.services.orchestrator import handle_chat
from backend.services.scene_contract import MissingContextError

router = APIRouter(prefix="/api/v1")


@router.post("/chat")
async def chat(req: ChatRequest):
    try:
        result = await handle_chat(req)
        return result.model_dump()
    except MissingContextError as exc:
        raise HTTPException(
            status_code=400,
            detail={"error": "missing_context", "scene_id": exc.scene_id, "missing": exc.missing},
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"后端调用失败: {exc}")
