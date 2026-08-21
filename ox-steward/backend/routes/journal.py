from fastapi import APIRouter, HTTPException, Query

from backend.plugins import journal
from backend.schemas.models import JournalAppend, JournalSave

router = APIRouter(prefix="/api/v1")


def _raise(exc: Exception) -> None:
    if isinstance(exc, journal.JournalError):
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    raise HTTPException(status_code=500, detail="记事读写失败") from exc


@router.get("/journal")
async def get_journal(date: str = Query(default="")):
    try:
        return journal.load_note(date).model_dump()
    except Exception as exc:
        _raise(exc)
        raise


@router.put("/journal")
async def put_journal(payload: JournalSave):
    try:
        return journal.save_note(payload.date, payload.content).model_dump()
    except Exception as exc:
        _raise(exc)
        raise


@router.post("/journal/append")
async def append_journal(payload: JournalAppend):
    try:
        return journal.append_line(payload.date, payload.text).model_dump()
    except Exception as exc:
        _raise(exc)
        raise
