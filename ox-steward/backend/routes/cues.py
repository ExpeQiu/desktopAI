from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.plugins import cues

router = APIRouter(prefix="/api/v1")


class CuePlayIn(BaseModel):
    kind: str = Field(default="water", min_length=1, max_length=32)
    demo: bool = True
    recurring_id: str = Field(default="", max_length=32)


class CueAckIn(BaseModel):
    id: str = Field(min_length=1, max_length=80)


@router.get("/cues/due")
async def cues_due():
    cue = await cues.peek_due()
    return {"ok": True, "cue": cue, "text": cues.WATER_TEXT}


@router.post("/cues/play")
async def cues_play(payload: CuePlayIn):
    try:
        cue = await cues.queue_demo(payload.kind, recurring_id=payload.recurring_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return cue


@router.post("/cues/ack")
async def cues_ack(payload: CueAckIn):
    return cues.ack_cue(payload.id)
