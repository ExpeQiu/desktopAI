# API 对照表

前缀：`http://127.0.0.1:8765`

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/health` | 存活；返回 backend / mock 状态 |
| GET | `/api/v1/scenes` | 场景合同列表 |
| GET | `/api/v1/scenes/{id}` | 合同详情 |
| POST | `/api/v1/chat` | 主控一轮对话 |
| GET | `/api/v1/quotes` | 指数/订阅行情 |
| GET | `/api/v1/reminders` | 提醒列表 |
| POST | `/api/v1/reminders` | 新增提醒 |
| DELETE | `/api/v1/reminders/{id}` | 删除提醒 |
| POST | `/api/v1/cues/play` | 排队演示动效（如喝水提醒） |
| GET | `/api/v1/cues/due` | 到期动效（半点喝水 / 演示） |
| POST | `/api/v1/cues/ack` | 确认已播放，避免重复 |
| GET | `/api/v1/tools` | 内置工具列表 |
| POST | `/api/v1/tools/{name}` | 执行工具 |
| GET | `/api/v1/head` | 头顶悬浮窗当前内容（最近提醒/固定/行情） |
| POST | `/api/v1/head/complete` | 完成当前头顶记录，不再显示 |
| GET | `/overlay/maintain.html` | 数字人维护面板 |
| GET | `/api/v1/maintain/status` | 健康、场景、Skill、工具、形象、runtime |
| GET | `/api/v1/maintain/runtime` | 形象与行为偏好 |
| PATCH | `/api/v1/maintain/runtime` | 保存偏好（不改 `.env` 密钥） |
| GET | `/api/v1/maintain/logs` | 最近结构化日志 |
| GET | `/api/v1/maintain/skills` | Skill 列表 |

鉴权：本地桌面助手默认不鉴权；上游 Hermes / OpenClaw / LLM 的 Key 只放服务端 `.env`。维护面板不回传任何 Key。
