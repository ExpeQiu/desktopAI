from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import app

ROOT = Path(__file__).resolve().parents[1]


def test_maintain_panel_files_are_in_project():
    overlay = ROOT / "overlay" / "renderer"
    assert (overlay / "maintain.html").exists()
    assert (overlay / "maintain.js").exists()
    assert (overlay / "maintain.css").exists()
    html = (overlay / "maintain.html").read_text(encoding="utf-8")
    assert "维护面板" in html
    main = (ROOT / "backend" / "main.py").read_text(encoding="utf-8")
    assert "maintain" in main
    renderer = (ROOT / "app" / "renderer" / "desktop-ticker.html").read_text(encoding="utf-8")
    assert 'data-action="maintain"' in renderer


def test_maintain_status_and_panel_served():
    with TestClient(app) as client:
        page = client.get("/overlay/maintain.html")
        assert page.status_code == 200
        assert "维护面板" in page.text
        status = client.get("/api/v1/maintain/status")
        assert status.status_code == 200
        payload = status.json()
        assert payload["ok"] is True
        assert payload["service"] == "desktopticker"
        reminders = client.get("/api/v1/reminders")
        assert reminders.status_code == 200
        quotes = client.get("/api/v1/quotes")
        assert quotes.status_code == 200
