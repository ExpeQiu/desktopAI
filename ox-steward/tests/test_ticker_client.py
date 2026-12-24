import asyncio

import httpx

from backend import ticker


_REAL_CLIENT = httpx.AsyncClient


def _client_factory(handler):
    def factory(*args, **kwargs):
        kwargs.pop("timeout", None)
        return _REAL_CLIENT(transport=httpx.MockTransport(handler))

    return factory


def test_list_reminders_parses_json(monkeypatch):
    def handler(request):
        assert request.url.path == "/api/v1/reminders"
        return httpx.Response(200, json=[{"id": "r1"}])

    monkeypatch.setattr(ticker.httpx, "AsyncClient", _client_factory(handler))
    assert asyncio.run(ticker.list_reminders()) == [{"id": "r1"}]


def test_client_returns_none_when_unreachable(monkeypatch):
    def boom(*args, **kwargs):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(ticker.httpx, "AsyncClient", boom)
    assert asyncio.run(ticker.list_reminders()) is None
    assert asyncio.run(ticker.get_quote()) is None


def test_client_returns_none_on_error_status(monkeypatch):
    def handler(request):
        return httpx.Response(500, json={"detail": "boom"})

    monkeypatch.setattr(ticker.httpx, "AsyncClient", _client_factory(handler))
    assert asyncio.run(ticker.complete_reminder("r1")) is False


def test_due_endpoint_passes_now(monkeypatch):
    seen: dict[str, str] = {}

    def handler(request):
        seen["path"] = request.url.path
        seen["now"] = request.url.params.get("now") or ""
        return httpx.Response(200, json=[{"id": "water", "slot": "2026-08-20T16:30"}])

    monkeypatch.setattr(ticker.httpx, "AsyncClient", _client_factory(handler))
    items = asyncio.run(ticker.list_recurring_due("2026-08-20T16:30:08+08:00"))
    assert items == [{"id": "water", "slot": "2026-08-20T16:30"}]
    assert seen["path"] == "/api/v1/recurring/due"
    assert seen["now"] == "2026-08-20T16:30:08+08:00"
