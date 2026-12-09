"""超级AI 出口：桌面小牛用协议 v2 客户端会话把管家原话送进 AgentCenter。"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import httpx

from backend.adapters.base import ChatBackend
from backend.config import DATA_DIR, settings
from backend.logger import get_logger
from backend.store import load_doc, save_doc

log = get_logger("ox-steward.agentcenter")

LINK_PATH = DATA_DIR / "data" / "agentcenter_link.json"
LINK_KEY = "agentcenter_link"
POLL_INTERVAL_SEC = 2.0
POLL_TIMES = 60


CLIENT_KIND = "client/v2"


def _client_id() -> str:
    return (settings.agentcenter_device_id or "ox-steward").strip() or "ox-steward"

DOWN_REPLY = "中台没开，这句话先留在桌面上。"
TOKEN_REPLY = "还没配置中台登记令牌。"
BAD_TOKEN_REPLY = "中台登记令牌不对。"


class AgentCenterBackend(ChatBackend):
    name = "agentcenter"

    def _base(self) -> str:
        return (settings.agentcenter_url or "").rstrip("/")

    async def health(self) -> bool:
        if not self._base():
            return False
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                resp = await client.get(self._base() + "/api/health")
                return resp.status_code < 400
        except Exception:
            return False

    async def chat(self, messages: list[dict], *, scene_id: str, conversation_id: str) -> str:
        text = next((m.get("content") for m in reversed(messages) if m.get("role") == "user"), "")
        text = str(text or "")
        if not (settings.agentcenter_enroll_token or "").strip():
            log.warning(
                "agentcenter_no_token",
                extra={"scene_id": scene_id, "conversation_id": conversation_id, "backend": self.name},
            )
            return TOKEN_REPLY
        link = _load_link()
        pending = (link.get("pending") or {}).get(conversation_id)
        last = (link.get("turns") or {}).get(conversation_id) or {}
        if not isinstance(last, dict):
            last = {}
        try:
            token = await _token(link)
            payload = await _turn(
                token,
                text,
                pending,
                conversation_id=conversation_id,
                confirmation_id=str(last.get("confirmation_id") or ""),
                last_href=str(last.get("href") or ""),
            )
        except _AuthExpired:
            link["client_token"] = ""
            _save_link(link)
            try:
                token = await _token(link, force=True)
                payload = await _turn(
                    token,
                    text,
                    pending,
                    conversation_id=conversation_id,
                    confirmation_id=str(last.get("confirmation_id") or ""),
                    last_href=str(last.get("href") or ""),
                )
            except _CenterError as exc:
                return _fail(scene_id, conversation_id, exc)
        except _CenterError as exc:
            return _fail(scene_id, conversation_id, exc)

        reply = str(payload.get("reply") or "").strip() or "中台没有回话。"
        href = str(payload.get("href") or "").strip()
        if href and href not in reply:
            reply = f"{reply}\n（{href}）"
        intent = str(payload.get("intent") or "")
        task_id = str(payload.get("task_id") or "")
        run_id = str(payload.get("run_id") or "")
        confirmation_id = str(payload.get("confirmation_id") or "")
        _remember(
            conversation_id,
            pending=payload.get("pending"),
            intent=intent,
            task_id=task_id,
            href=href,
            run_id=run_id,
            confirmation_id=confirmation_id,
        )
        if task_id and token:
            schedule_watch(token, task_id, conversation_id)
        log.info(
            "agentcenter_turn",
            extra={
                "scene_id": scene_id,
                "conversation_id": conversation_id,
                "backend": self.name,
                "intent": intent or None,
                "task_id": task_id or None,
                "run_id": run_id or None,
                "client_kind": CLIENT_KIND,
            },
        )
        return reply


class _CenterError(Exception):
    def __init__(self, reply: str):
        self.reply = reply
        super().__init__(reply)


class _AuthExpired(_CenterError):
    def __init__(self):
        super().__init__(BAD_TOKEN_REPLY)


def _load_link() -> dict:
    data = load_doc(LINK_KEY, {}, LINK_PATH)
    if not isinstance(data, dict):
        data = {}
    data.setdefault("client_token", "")
    data.setdefault("expires_at", "")
    data.setdefault("pending", {})
    data.setdefault("turns", {})
    return data


def _save_link(data: dict) -> None:
    save_doc(LINK_KEY, data, LINK_PATH)


def _remember(
    conversation_id: str,
    *,
    pending,
    intent: str,
    task_id: str,
    href: str,
    run_id: str,
    confirmation_id: str,
) -> None:
    link = _load_link()
    pending_map = link.setdefault("pending", {})
    if isinstance(pending, dict) and pending:
        pending_map[conversation_id] = pending
    else:
        pending_map.pop(conversation_id, None)
    turns = link.setdefault("turns", {})
    turns[conversation_id] = {
        "intent": intent,
        "task_id": task_id,
        "href": href,
        "run_id": run_id,
        "confirmation_id": confirmation_id,
    }
    _save_link(link)


def take_turn_meta(conversation_id: str) -> dict:
    link = _load_link()
    last = (link.get("turns") or {}).get(conversation_id) or {}
    if not isinstance(last, dict):
        return {}
    return {
        "intent": last.get("intent") or "",
        "task_id": last.get("task_id") or "",
        "href": last.get("href") or "",
        "run_id": last.get("run_id") or "",
        "confirmation_id": last.get("confirmation_id") or "",
    }


def schedule_watch(token: str, task_id: str, conversation_id: str) -> None:
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    loop.create_task(watch_task(token, task_id, conversation_id))


async def watch_task(token: str, task_id: str, conversation_id: str) -> None:
    from backend.services import head as head_svc

    reply = "任务还在跑，稍后再看。"
    for _ in range(POLL_TIMES):
        await asyncio.sleep(POLL_INTERVAL_SEC)
        try:
            spoken = await _task(token, task_id)
        except _CenterError:
            log.warning(
                "agentcenter_poll_fail",
                extra={"conversation_id": conversation_id, "task_id": task_id, "backend": "agentcenter"},
            )
            return
        if spoken.get("done"):
            reply = str(spoken.get("reply") or "任务已结束。")
            break
    head_svc.record_notice("chat", "中台", reply)
    log.info(
        "agentcenter_task",
        extra={
            "conversation_id": conversation_id,
            "task_id": task_id,
            "backend": "agentcenter",
            "run_id": task_id,
        },
    )


def _fail(scene_id: str, conversation_id: str, exc: _CenterError) -> str:
    log.warning(
        "agentcenter_fail",
        extra={"scene_id": scene_id, "conversation_id": conversation_id, "backend": "agentcenter"},
    )
    return exc.reply


def _token_fresh(link: dict) -> str:
    if link.get("client_kind") != CLIENT_KIND:
        return ""
    token = str(link.get("client_token") or "")
    if not token:
        return ""
    raw = str(link.get("expires_at") or "")
    if not raw:
        return token
    try:
        when = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return ""
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    if when <= datetime.now(timezone.utc) + timedelta(seconds=60):
        return ""
    return token


async def _center_id() -> str:
    pinned = (settings.agentcenter_center_id or "").strip()
    if pinned:
        return pinned
    resp = await _get("/api/health")
    if resp.status_code >= 400:
        raise _CenterError(DOWN_REPLY)
    center = str(_json_body(resp).get("center_id") or "").strip()
    if not center:
        raise _CenterError(DOWN_REPLY)
    return center


async def _token(link: dict, *, force: bool = False) -> str:
    current = "" if force else _token_fresh(link)
    if current:
        return current
    body = {
        "enroll_token": settings.agentcenter_enroll_token,
        "center_id": await _center_id(),
        "client_id": _client_id(),
        "workspace_id": settings.agentcenter_workspace or "cyber",
        "device_id": _client_id(),
        "protocol_version": 2,
    }
    resp = await _post("/api/v2/clients/enroll", body)
    if resp.status_code == 401:
        raise _CenterError(BAD_TOKEN_REPLY)
    if resp.status_code >= 400:
        raise _CenterError(DOWN_REPLY)
    data = _json_body(resp)
    token = str(data.get("client_token") or "")
    if not token:
        raise _CenterError(DOWN_REPLY)
    link["client_token"] = token
    link["client_kind"] = CLIENT_KIND
    link["expires_at"] = str(data.get("expires_at") or "")
    link["center_id"] = str(data.get("center_id") or body["center_id"])
    _save_link(link)
    log.info(
        "agentcenter_enrolled",
        extra={
            "backend": "agentcenter",
            "run_id": _client_id(),
            "client_kind": CLIENT_KIND,
        },
    )
    return token


async def _turn(
    token: str,
    text: str,
    pending,
    *,
    conversation_id: str,
    confirmation_id: str,
    last_href: str,
) -> dict:
    body = {
        "text": text,
        "workspace_slug": settings.agentcenter_workspace or "cyber",
        "pending": pending if isinstance(pending, dict) else None,
        "session_id": conversation_id,
        "confirmation_id": confirmation_id,
        "last_href": last_href,
    }
    resp = await _post("/api/super-ai/client/turn", body, token=token)
    if resp.status_code == 401:
        raise _AuthExpired()
    if resp.status_code >= 400:
        raise _CenterError(DOWN_REPLY)
    data = _json_body(resp)
    return data if isinstance(data, dict) else {}


async def _task(token: str, task_id: str) -> dict:
    url = f"{_root()}/api/super-ai/client/tasks/{task_id}"
    try:
        async with httpx.AsyncClient(timeout=settings.agentcenter_timeout_sec or 30) as client:
            resp = await client.get(url, headers=_headers(token))
    except Exception as exc:
        raise _CenterError(DOWN_REPLY) from exc
    if resp.status_code >= 400:
        raise _CenterError(DOWN_REPLY)
    data = _json_body(resp)
    return data if isinstance(data, dict) else {}


def _json_body(resp: httpx.Response) -> dict:
    try:
        data = resp.json()
    except Exception as exc:
        raise _CenterError(DOWN_REPLY) from exc
    return data if isinstance(data, dict) else {}


def _root() -> str:
    return (settings.agentcenter_url or "").rstrip("/")


def _headers(token: str = "") -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-Client-Token"] = token
    return headers


async def _get(path: str) -> httpx.Response:
    try:
        async with httpx.AsyncClient(timeout=settings.agentcenter_timeout_sec or 30) as client:
            return await client.get(_root() + path)
    except Exception as exc:
        raise _CenterError(DOWN_REPLY) from exc


async def _post(path: str, body: dict, token: str = "") -> httpx.Response:
    try:
        async with httpx.AsyncClient(timeout=settings.agentcenter_timeout_sec or 30) as client:
            return await client.post(_root() + path, headers=_headers(token), json=body)
    except Exception as exc:
        raise _CenterError(DOWN_REPLY) from exc
