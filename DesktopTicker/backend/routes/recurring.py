from fastapi import APIRouter, HTTPException

from backend.plugins import recurring
from backend.schemas.models import RecurringIn, RecurringPatch, RuntimePatch
from backend.services import runtime as runtime_svc

router = APIRouter(prefix="/api/v1")


@router.get("/recurring")
async def list_recurring():
    items = recurring.list_recurring()
    return [
        {**item.model_dump(), "schedule": recurring.describe(item)}
        for item in items
    ]


@router.post("/recurring")
async def create_recurring(payload: RecurringIn):
    item = recurring.add_recurring(payload)
    return {**item.model_dump(), "schedule": recurring.describe(item)}


@router.patch("/recurring/{item_id}")
async def update_recurring(item_id: str, payload: RecurringPatch):
    item = recurring.patch_recurring(item_id, payload)
    if item is None:
        raise HTTPException(status_code=404, detail="周期提醒不存在")
    if item.id == recurring.WATER_ID and payload.enabled is not None:
        runtime_svc.patch(RuntimePatch(water_remind=item.enabled))
    return {**item.model_dump(), "schedule": recurring.describe(item)}


@router.delete("/recurring/{item_id}")
async def remove_recurring(item_id: str):
    result = recurring.delete_recurring(item_id)
    if result == "builtin":
        raise HTTPException(status_code=400, detail="内置半点喝水不能删除，可关闭")
    if result == "missing":
        raise HTTPException(status_code=404, detail="周期提醒不存在")
    return {"ok": True}
