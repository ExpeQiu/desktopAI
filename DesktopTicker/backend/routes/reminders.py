from fastapi import APIRouter, HTTPException

from backend.plugins import reminders
from backend.schemas.models import ReminderIn

router = APIRouter(prefix="/api/v1")


@router.get("/reminders")
async def list_reminders():
    return [item.model_dump() for item in reminders.list_reminders()]


@router.post("/reminders")
async def create_reminder(payload: ReminderIn):
    return reminders.add_reminder(payload).model_dump()


@router.post("/reminders/{reminder_id}/complete")
async def complete_reminder(reminder_id: str):
    ok = reminders.complete_reminder(reminder_id)
    if not ok:
        raise HTTPException(status_code=404, detail="提醒不存在")
    return {"ok": True}


@router.delete("/reminders/{reminder_id}")
async def remove_reminder(reminder_id: str):
    ok = reminders.delete_reminder(reminder_id)
    if not ok:
        raise HTTPException(status_code=404, detail="提醒不存在")
    return {"ok": True}
