from pathlib import Path

from fastapi.testclient import TestClient

from backend.config import Settings
from backend.logger import get_logger
from backend.main import app

ROOT = Path(__file__).resolve().parents[1]


def test_health_reports_desktopticker():
    with TestClient(app) as client:
        payload = client.get("/health").json()
    assert payload["service"] == "desktopticker"
    assert payload["app_version"] == "0.1.0"


def test_default_port_does_not_collide_with_ox_steward():
    assert Settings.model_fields["port"].default == 8768


def test_electron_shell_defaults_match_backend():
    for rel in ("app/main.js", "app/preload.js", "app/renderer/desktop-ticker.js"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "8765" not in text, rel


def test_forked_logger_names_are_rewritten():
    assert get_logger("ox-steward.store").name == "desktopticker.store"
    assert get_logger("ox-steward").name == "desktopticker"
