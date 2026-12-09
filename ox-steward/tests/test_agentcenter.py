"""管家场景转发到超级AI；行情不离开本机。"""

import asyncio

import httpx

from backend.adapters import agentcenter as ac
from backend.config import settings
from backend.schemas.models import ChatRequest
from backend.services.orchestrator import handle_chat


class _Resp:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def json(self):
        return self._payload


class _Client:
    posts: list[dict] = []
    gets: list[str] = []
    task_done = False

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def get(self, url, headers=None):
        _Client.gets.append(url)
        if url.endswith("/api/health"):
            return _Resp({"status": "ok"})
        if _Client.task_done:
            return _Resp({"task_id": "t1", "status": "completed", "done": True, "reply": "周报好了。"})
        return _Resp({"task_id": "t1", "status": "queued", "done": False, "reply": "任务仍在排队。"})

    async def post(self, url, headers=None, json=None):
        _Client.posts.append({"url": url, "headers": headers or {}, "json": json or {}})
        if url.endswith("/clients/enroll"):
            assert json["protocol_version"] == 2
            assert json["center_id"] == "center-1"
            assert json["client_id"] == "ox-steward"
            return _Resp({
                "client_token": "devtok",
                "client_id": "ox-steward",
                "center_id": "center-1",
                "expires_at": "2099-01-01T00:00:00Z",
            })
        assert headers["X-Client-Token"] == "devtok"
        assert json["session_id"]
        text = json["text"]
        if "确认" not in text:
            return _Resp({
                "run_id": "r1",
                "reply": "将交给助手，回复确认后执行。",
                "intent": "create_task",
                "service": "tasks",
                "href": "",
                "pending": {
                    "action": "create_task",
                    "prompt": "整理周报",
                    "agent_id": "a1",
                    "agent_name": "助手",
                    "runtime": "openclaw",
                },
                "task_id": "",
                "task_status": "",
                "confirmation_id": "cfm-1",
            })
        assert json["pending"]["prompt"] == "整理周报"
        return _Resp({
            "run_id": "r2",
            "reply": "已交给 AgentCenter 执行，当前排队。",
            "intent": "confirm_create",
            "service": "tasks",
            "href": "/cyber/tasks/detail?id=t1",
            "pending": None,
            "task_id": "t1",
            "task_status": "queued",
        })


class _Down:
    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def post(self, url, headers=None, json=None):
        raise httpx.ConnectError("refused")


def _enable(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "ai_mock_mode", False)
    monkeypatch.setattr(settings, "steward_backend", "agentcenter")
    monkeypatch.setattr(settings, "agentcenter_url", "http://center.test")
    monkeypatch.setattr(settings, "agentcenter_enroll_token", "secret")
    monkeypatch.setattr(settings, "agentcenter_device_id", "ox-steward")
    monkeypatch.setattr(settings, "agentcenter_center_id", "center-1")
    monkeypatch.setattr(settings, "agentcenter_workspace", "cyber")
    monkeypatch.setattr(ac, "LINK_PATH", tmp_path / "link.json")
    watched = []
    monkeypatch.setattr(ac, "schedule_watch", lambda token, task_id, conversation_id: watched.append(task_id))
    return watched


def test_steward_round_keeps_pending(monkeypatch, tmp_path):
    watched = _enable(monkeypatch, tmp_path)
    _Client.posts = []
    monkeypatch.setattr(httpx, "AsyncClient", _Client)

    async def scenario():
        first = await handle_chat(ChatRequest(
            user_message="帮我建一个任务：整理周报",
            scene_id="auto",
        ))
        assert first.backend == "agentcenter"
        assert first.scene_id == "steward"
        assert "确认" in first.reply
        assert first.data["intent"] == "create_task"
        assert first.data["task_id"] == ""
        second = await handle_chat(ChatRequest(
            user_message="确认",
            scene_id="auto",
            conversation_id=first.conversation_id,
        ))
        assert second.data["task_id"] == "t1"
        assert "/cyber/tasks/detail?id=t1" in second.reply
        return second

    asyncio.run(scenario())
    enrolls = [item for item in _Client.posts if item["url"].endswith("/clients/enroll")]
    turns = [item for item in _Client.posts if item["url"].endswith("/client/turn")]
    assert len(enrolls) == 1
    assert len(turns) == 2
    assert turns[1]["json"]["pending"]["action"] == "create_task"
    assert turns[0]["json"]["session_id"] == turns[1]["json"]["session_id"]
    assert turns[1]["json"]["confirmation_id"] == "cfm-1"
    assert watched == ["t1"]


def test_quote_stays_local(monkeypatch, tmp_path):
    _enable(monkeypatch, tmp_path)
    _Client.posts = []
    monkeypatch.setattr(httpx, "AsyncClient", _Client)

    async def fake_quote(symbol=None):
        return {"title": "沪深300", "price": "1", "change": "0", "change_pct": "0", "status": "开市"}

    monkeypatch.setattr("backend.services.orchestrator.quotes.get_quote", fake_quote)
    result = asyncio.run(handle_chat(ChatRequest(user_message="上证怎么样", scene_id="auto")))
    assert result.scene_id == "quote"
    assert result.backend == "agentcenter"
    assert "沪深300" in result.reply
    assert _Client.posts == []


def test_center_down_keeps_bubble(monkeypatch, tmp_path):
    _enable(monkeypatch, tmp_path)
    monkeypatch.setattr(httpx, "AsyncClient", _Down)
    result = asyncio.run(handle_chat(ChatRequest(user_message="有哪些进行中的任务", scene_id="steward")))
    assert result.reply == ac.DOWN_REPLY


def test_watch_task_writes_head(monkeypatch, tmp_path):
    _enable(monkeypatch, tmp_path)
    _Client.gets = []
    _Client.task_done = False
    monkeypatch.setattr(httpx, "AsyncClient", _Client)
    monkeypatch.setattr(ac, "POLL_INTERVAL_SEC", 0)
    monkeypatch.setattr(ac, "POLL_TIMES", 2)
    notes = []

    def record(kind, title, body):
        notes.append((kind, title, body))
        return {}

    monkeypatch.setattr("backend.services.head.record_notice", record)

    async def scenario():
        _Client.task_done = False
        await ac.watch_task("devtok", "t1", "c1")

    asyncio.run(scenario())
    assert notes[-1][1] == "中台"
    assert "稍后再看" in notes[-1][2]

    async def done():
        _Client.task_done = True
        notes.clear()
        await ac.watch_task("devtok", "t1", "c1")

    asyncio.run(done())
    assert notes[-1][2] == "周报好了。"
