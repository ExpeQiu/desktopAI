from __future__ import annotations

import json
from pathlib import Path

from backend.config import DATA_DIR, settings


def tail_logs(limit: int = 80) -> list[dict]:
    limit = max(1, min(int(limit), 300))
    log_dir = Path(settings.log_dir)
    if not log_dir.is_absolute():
        log_dir = DATA_DIR / log_dir
    path = log_dir / "desktopticker.log"
    if not path.exists():
        # 兼容改名前的日志文件，维护面板仍能看到历史。
        path = log_dir / "ox-steward.log"
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()[-limit:]
    rows: list[dict] = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
            if isinstance(payload, dict):
                rows.append(payload)
                continue
        except json.JSONDecodeError:
            pass
        rows.append({"level": "INFO", "msg": line})
    return rows
