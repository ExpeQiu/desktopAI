from fastapi import APIRouter, Request, Response

from backend.ticker import forward

router = APIRouter(prefix="/api/v1")


@router.api_route("/quotes", methods=["GET"])
async def proxy_quotes(request: Request) -> Response:
    return await forward(request)


@router.api_route("/reminders", methods=["GET", "POST"])
@router.api_route("/reminders/{reminder_id}", methods=["DELETE"])
@router.api_route("/reminders/{reminder_id}/complete", methods=["POST"])
async def proxy_reminders(request: Request, reminder_id: str = "") -> Response:
    return await forward(request)


@router.api_route("/recurring", methods=["GET", "POST"])
@router.api_route("/recurring/{item_id}", methods=["PATCH", "DELETE"])
async def proxy_recurring(request: Request, item_id: str = "") -> Response:
    return await forward(request)


@router.api_route("/journal", methods=["GET", "PUT"])
@router.api_route("/journal/append", methods=["POST"])
async def proxy_journal(request: Request) -> Response:
    return await forward(request)
