# API 对照表

前缀：`http://127.0.0.1:8765`

> `/api/v1/quotes`、`/api/v1/reminders`、`/api/v1/recurring`、`/api/v1/journal` 由 `routes/ticker_proxy.py` 原样转发到 DesktopTicker（`TICKER_URL`，默认 `http://127.0.0.1:8768`），本项目不再实现；DesktopTicker 未启动时返回 502。
> 数字人内核自己读取业务数据走 `backend/ticker.py` 的客户端函数，其中 `GET /api/v1/recurring/due` 只存在于 DesktopTicker，不在本端口暴露。

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/health` | 存活；返回 backend / mock / openclaw_agent_id |
| GET | `/api/v1/scenes` | 场景合同列表 |
| GET | `/api/v1/scenes/{id}` | 合同详情 |
| POST | `/api/v1/chat` | 主控一轮对话。`STEWARD_BACKEND=agentcenter` 时，仅 `steward` 场景把原话转到 AgentCenter 协议 v2：`POST /api/v2/clients/enroll` 后 `POST /api/super-ai/client/turn` |
| GET | `/api/v1/quotes` | 指数/订阅行情 |
| GET | `/api/v1/reminders` | 提醒列表 |
| POST | `/api/v1/reminders` | 新增提醒 |
| DELETE | `/api/v1/reminders/{id}` | 删除提醒 |
| POST | `/api/v1/cues/play` | 排队演示动效（如喝水提醒） |
| GET | `/api/v1/cues/due` | 到期动效（半点喝水 / 演示） |
| POST | `/api/v1/cues/ack` | 确认已播放，避免重复 |
| GET | `/api/v1/recurring` | 周期性提醒列表（含内置半点喝水） |
| POST | `/api/v1/recurring` | 新增周期性提醒 |
| PATCH | `/api/v1/recurring/{id}` | 更新/开关周期提醒 |
| DELETE | `/api/v1/recurring/{id}` | 删除（内置喝水不可删） |
| GET | `/api/v1/tools` | 内置工具列表 |
| POST | `/api/v1/tools/{name}` | 执行工具 |
| GET | `/api/v1/head` | 头顶悬浮窗当前内容（最近提醒/固定/行情） |
| POST | `/api/v1/head/complete` | 完成当前头顶记录，不再显示 |
| GET | `/api/v1/journal` | 读今日/指定日 Obsidian 记事（`?date=YYYY-MM-DD`） |
| PUT | `/api/v1/journal` | 覆盖写入当日 Markdown |
| POST | `/api/v1/journal/append` | 追加一条（自动加时间） |
| GET | `/overlay/maintain.html` | 数字人维护面板 |
| GET | `/api/v1/maintain/status` | 健康、场景、Skill、工具、形象、runtime、data_dir、openclaw_agent_id |
| GET | `/api/v1/maintain/runtime` | 形象与行为偏好 |
| PATCH | `/api/v1/maintain/runtime` | 保存偏好（含 `pose_action`：idle/walk/sit/handstand/flip/sleep） |
| GET | `/api/v1/maintain/logs` | 最近结构化日志 |
| GET | `/api/v1/maintain/skills` | Skill 列表 |

鉴权：本地桌面助手默认不鉴权；上游 Hermes / OpenClaw / LLM 的 Key 只放服务端 `.env`。维护面板不回传任何 Key。
