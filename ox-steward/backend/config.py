from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ai_mock_mode: bool = True
    steward_backend: str = "mock"
    host: str = "127.0.0.1"
    port: int = 8765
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

    quote_source: str = "mock"
    quote_symbol: str = "sh000300"
    quote_title: str = "仿真盘(模拟)奖励"
    quote_interval_sec: int = 5


settings = Settings()
