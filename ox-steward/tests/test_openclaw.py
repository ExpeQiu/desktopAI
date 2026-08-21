import asyncio

from backend.adapters.openclaw import OpenClawBackend
from backend.config import settings


class _FakeResp:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"status {self.status_code}")

    def json(self):
        return self._payload


class _FakeClient:
    def __init__(self, *args, **kwargs):
        self.kwargs = kwargs

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def get(self, url, headers=None):
        assert url.endswith("/v1/models")
        assert headers["x-openclaw-agent-id"] == "main"
        return _FakeResp({"data": [{"id": "openclaw"}, {"id": "openclaw/main"}]})

    async def post(self, url, headers=None, json=None):
        assert url.endswith("/v1/chat/completions")
        assert json["model"] == "openclaw/main"
        assert json["user"].startswith("ox-steward:")
        assert json["messages"][0]["content"] == "你好"
        assert headers["x-openclaw-agent-id"] == "main"
        return _FakeResp({
            "choices": [{"message": {"content": "pong · 小二"}}],
        })


def test_openclaw_defaults_to_main():
    assert settings.openclaw_agent_id == "main"
    assert settings.openclaw_model == "openclaw/main"


def test_openclaw_health_and_chat(monkeypatch):
    import httpx

    monkeypatch.setattr(httpx, "AsyncClient", _FakeClient)
    backend = OpenClawBackend()
    assert asyncio.run(backend.health()) is True
    reply = asyncio.run(backend.chat(
        [{"role": "user", "content": "你好"}],
        scene_id="steward",
        conversation_id="conv1",
    ))
    assert "小二" in reply
