from fastapi import APIRouter, Query

from backend.plugins.quotes import get_quote

router = APIRouter(prefix="/api/v1")


@router.get("/quotes")
async def quotes(symbol: str | None = Query(default=None)):
    return await get_quote(symbol)
