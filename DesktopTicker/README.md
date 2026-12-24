# DesktopTicker

DesktopTicker 是桌面工作台，接管行情、日程、提醒和 Obsidian 今日记事。业务数据由项目内 FastAPI 服务提供，默认用 SQLite 存到 iCloud `database/desktopAI`，并写出 SQL dump，便于不同电脑共用。

## 启动

```bash
cd DesktopTicker
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
npm install
npm start
```

Electron 启动时会自动拉起 `backend.main:app`，服务地址为 `http://127.0.0.1:8768`。也可以单独启动服务：

```bash
PYTHONPATH=. .venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8768
```

端口 8768 是有意与 `ox-steward`（8765）错开的：ox-steward 的维护面板会把行情、日程、提醒、记事转发到这里（`TICKER_URL`）。

## 业务接口

- `/api/v1/quotes` 行情
- `/api/v1/reminders` 一次性提醒
- `/api/v1/recurring` 周期提醒
- `/api/v1/recurring/due` 当前时刻到期的周期提醒（带 `slot`，供 ox-steward 触发 cue 动效）
- `/api/v1/journal` 今日记事
- `/overlay/maintain.html` 维护面板
- `/api/v1/maintain/status` 维护状态

DesktopTicker 不读取 `ox-steward` 的密钥、数据库或 JSON 文件。迁移后的数据目录是 `DesktopTicker/data`。
