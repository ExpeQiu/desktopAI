from fastapi.testclient import TestClient

from backend.main import app


def test_due_returns_water_on_half_hour():
    with TestClient(app) as client:
        resp = client.get("/api/v1/recurring/due", params={"now": "2026-08-20T16:30:00+08:00"})
    assert resp.status_code == 200
    items = resp.json()
    assert any(item["id"] == "water" and item["slot"] == "2026-08-20T16:30" for item in items)


def test_due_empty_off_slot():
    with TestClient(app) as client:
        resp = client.get("/api/v1/recurring/due", params={"now": "2026-08-20T16:17:00+08:00"})
    assert resp.status_code == 200
    assert resp.json() == []


def test_due_rejects_bad_now():
    with TestClient(app) as client:
        resp = client.get("/api/v1/recurring/due", params={"now": "not-a-time"})
    assert resp.status_code == 400
