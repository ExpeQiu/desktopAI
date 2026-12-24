from fastapi import APIRouter

from backend.logger import get_logger
from backend.schemas.models import HeadCompleteIn, HeadNoticeIn
from backend.services import head as head_svc

router = APIRouter(prefix="/api/v1")
log = get_logger("ox-steward.head")


@router.get("/head")
async def get_head():
    return await head_svc.resolve()


@router.put("/head/notice")
async def put_head_notice(payload: HeadNoticeIn):
    notice = head_svc.record_notice(payload.kind, payload.title, payload.body)
    log.info("head_notice_api", extra={"skill_name": "head", "run_id": notice.get("kind")})
    return await head_svc.resolve()


@router.post("/head/complete")
async def complete_head(payload: HeadCompleteIn):
    card = await head_svc.complete(payload.kind, payload.id)
    log.info("head_complete_api", extra={"skill_name": "head", "run_id": payload.kind})
    return card
