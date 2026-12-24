from __future__ import annotations

import os
import sys
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _resolve_root() -> Path:
    override = os.environ.get("OX_ROOT", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass)
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def _resolve_data_dir(root: Path) -> Path:
    override = os.environ.get("OX_DATA_DIR", "").strip()
    path = Path(override).expanduser().resolve() if override else root
    path.mkdir(parents=True, exist_ok=True)
    (path / "data").mkdir(parents=True, exist_ok=True)
    (path / "logs").mkdir(parents=True, exist_ok=True)
    return path


def _env_file(root: Path, data_dir: Path) -> str:
    packaged = data_dir / ".env"
    if packaged.exists():
        return str(packaged)
    dev = root / ".env"
    if dev.exists():
        return str(dev)
    return str(packaged)


ROOT = _resolve_root()
DATA_DIR = _resolve_data_dir(ROOT)
OPENCLAW_ENV = Path.home() / ".openclaw" / ".env"


def _openclaw_token_fallback() -> str:
    if not OPENCLAW_ENV.exists():
        return ""
    try:
        for line in OPENCLAW_ENV.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("OPENCLAW_GATEWAY_TOKEN="):
                return stripped.split("=", 1)[1].strip().strip('"').strip("'")
    except OSError:
        return ""
    return ""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_env_file(ROOT, DATA_DIR),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ai_mock_mode: bool = True
    steward_backend: str = "mock"
    host: str = "127.0.0.1"
    port: int = 8768
    log_level: str = "INFO"
    log_dir: str = "logs"

    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"

    hermes_chat_api_url: str = "http://127.0.0.1:8000/api/v1/chat/completions"
    hermes_chat_api_key: str = ""

    openclaw_gateway_url: str = "http://127.0.0.1:18789"
    openclaw_chat_path: str = "/v1/chat/completions"
    openclaw_gateway_token: str = ""
    openclaw_agent_id: str = "main"
    openclaw_model: str = ""
    openclaw_timeout_sec: float = 180

    agentcenter_url: str = "http://127.0.0.1:8013"
    agentcenter_enroll_token: str = ""
    agentcenter_center_id: str = ""
    agentcenter_device_id: str = "ox-steward"
    agentcenter_device_name: str = "桌面小牛"
    agentcenter_workspace: str = "cyber"
    agentcenter_platform: str = "desktop"
    agentcenter_channel: str = "desktop"
    agentcenter_timeout_sec: float = 30

    quote_source: str = "mock"
    quote_symbol: str = "sh000300"
    quote_title: str = "仿真盘(模拟)奖励"
    quote_stocks: str = "sh600519,sz300750,sh600036"
    quote_interval_sec: int = 5
    # stock：行情卡个股跟随本机 stock 当前持仓；env：只用 QUOTE_STOCKS
    quote_holdings_source: str = "stock"
    stock_base_url: str = "http://127.0.0.1:3003"
    quote_holdings_cache_sec: int = 60
    quote_stocks_limit: int = 8

    journal_vault_dir: str = ""
    journal_fallback_dir: str = ""

    # 空则 iCloud 可用时走 SQLite；验收设 OX_STORE=json
    ox_store: str = ""
    database_url: str = ""
    sqlite_path: str = ""

    @model_validator(mode="after")
    def fill_openclaw(self):
        token = (self.openclaw_gateway_token or "").strip()
        if not token:
            object.__setattr__(self, "openclaw_gateway_token", _openclaw_token_fallback())
        agent = (self.openclaw_agent_id or "main").strip() or "main"
        object.__setattr__(self, "openclaw_agent_id", agent)
        model = (self.openclaw_model or "").strip()
        if not model:
            object.__setattr__(self, "openclaw_model", f"openclaw/{agent}")
        return self


settings = Settings()
