from datetime import datetime

from fastapi import APIRouter, HTTPException, Query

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


@router.get("/recurring/due")
async def due_recurring(now: str | None = Query(default=None)):
    """当前时刻到期的周期提醒，供数字人内核触发 cue 动效。"""
    if now:
        try:
            moment = datetime.fromisoformat(now)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="now 须为 ISO 时间") from exc
    else:
        moment = datetime.now().astimezone()
    due = []
    for item in recurring.list_recurring():
        if not item.enabled:
            continue
        slot = recurring.current_slot(item, moment)
        if slot:
            due.append({**item.model_dump(), "schedule": recurring.describe(item), "slot": slot})
    return due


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
