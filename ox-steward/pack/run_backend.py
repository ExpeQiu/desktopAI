"""打包后的 FastAPI 入口：由 Electron 拉起，不依赖系统 Python。"""

from __future__ import annotations

import os

import uvicorn

from backend.config import settings
from backend.main import app


def main() -> None:
    host = os.environ.get("HOST", settings.host)
    port = int(os.environ.get("PORT", str(settings.port)))
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
