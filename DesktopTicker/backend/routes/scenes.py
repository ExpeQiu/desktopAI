from fastapi import APIRouter, HTTPException

from backend.services.scene_contract import get_scene, load_scenes

router = APIRouter(prefix="/api/v1")


@router.get("/scenes")
async def list_scenes():
    return [c.model_dump() for c in load_scenes().values()]


@router.get("/scenes/{scene_id}")
async def scene_detail(scene_id: str):
    try:
        return get_scene(scene_id).model_dump()
    except KeyError:
        raise HTTPException(status_code=404, detail=f"未知场景: {scene_id}")
