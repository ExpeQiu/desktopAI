"""结构化日志：JSON 行，带 scene_id / skill_name / conversation_id 等业务键。"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.config import DATA_DIR, settings


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        for key in (
            "scene_id",
            "skill_name",
            "skill_names",
            "conversation_id",
            "backend",
            "run_id",
            "tool_name",
            "symbol",
            "panel",
            "cue_kind",
            "cue_id",
            "agent_id",
            "intent",
            "task_id",
            "pose_action",
            "journal_date",
            "storage",
        ):
            val = getattr(record, key, None)
            if val is not None:
                payload[key] = val
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


LOGGER_PREFIX = "desktopticker"
LOG_FILE_NAME = "desktopticker.log"


def get_logger(name: str = LOGGER_PREFIX) -> logging.Logger:
    # 与 ox-steward 共用代码里的 "ox-steward.*" 统一改写成 desktopticker.*，
    # 这样两份 fork 文件可以保持逐字节一致，日志仍能区分来源。
    if name == "ox-steward" or name.startswith("ox-steward."):
        name = LOGGER_PREFIX + name[len("ox-steward") :]
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    logger.setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))
    logger.propagate = False

    stream = logging.StreamHandler(sys.stdout)
    stream.setFormatter(JsonFormatter())
    logger.addHandler(stream)

    log_dir = Path(settings.log_dir)
    if not log_dir.is_absolute():
        log_dir = DATA_DIR / log_dir
    log_dir.mkdir(parents=True, exist_ok=True)
    file_handler = logging.FileHandler(log_dir / LOG_FILE_NAME, encoding="utf-8")
    file_handler.setFormatter(JsonFormatter())
    logger.addHandler(file_handler)
    return logger
