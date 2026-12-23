# 桌面小牛 ox-steward（数字人内核）

始终置顶的桌面数字人内核。负责数字人姿态、气泡、cue 动效、场景合同和 AI 管家对话。行情、日程、提醒与 **Obsidian 今日记事** 已迁移到同级项目 `DesktopTicker`。

整点 / 半点会走到屏幕中间，面对你说：「主人，该喝水了～！」维护面板「提醒」页可立即演示。

架构：**模板 2**（参考 `/Volumes/Lexar/git/03T/TPDHermes`）。壳是 Electron 透明层，不是 Next。

```bash
cd ox-steward
./scripts/start.sh      # 后端 + 悬浮数字人
./scripts/stop.sh
./scripts/verify.sh     # Mock 验收
./scripts/package-dmg.sh  # 打 Mac 安装包并装进「应用程序」
./scripts/autostart.sh install   # 登录自启：打开「应用程序 / 桌面小牛」
./scripts/autostart.sh uninstall
```

本地安装：打开 `dist/OxSteward-0.1.1-arm64.dmg`，把「桌面小牛」拖到「应用程序」。若系统提示未验证开发者，右键图标 → 打开。请从「应用程序」打开，不要打开仍挂载的旧 DMG 卷「桌面小牛」。

姿态、头顶消息与数字人运行状态默认进 iCloud `database/desktopAI` 的 SQLite / SQL dump，不同电脑可共用。行情、日程、提醒与记事数据由 `DesktopTicker` 管理。仍可用 `OX_STORE=postgres` 回到本机 PostgreSQL。

```bash
./scripts/init-pg.sh    # 建库并写入 DATABASE_URL
```

`.env` 与密钥仍按启动方式分目录；业务数据共用 PG：

| 启动方式 | `.env` / 日志 | 记事 |
|---|---|---|
| 应用程序里的「桌面小牛」 | `~/Library/Application Support/ox-steward/` | 默认 Obsidian Everyday |
| `./scripts/start.sh` 开发态 | 仓库内 `ox-steward/.env` | 同上 vault |

维护面板「概览」会显示当前进程实际在用的数据目录。

默认 `AI_MOCK_MODE=true`。管家对话改走 AgentCenter 超级AI 时：

- `AI_MOCK_MODE=false`
- `STEWARD_BACKEND=agentcenter`
- `AGENTCENTER_URL=http://47.113.225.93:8080`（本机中台则用 `http://127.0.0.1:8013`）
- `AGENTCENTER_ENROLL_TOKEN` 与中台 `FLEET_ENROLL_TOKEN` 相同
- `AGENTCENTER_CENTER_ID` 可留空，启动后从云端 `/api/health` 的 `center_id` 读取

桌面小牛走协议 v2 客户端会话：`POST /api/v2/clients/enroll` 换 `client_token`，管家原话发到 `POST /api/super-ai/client/turn`。这条会话只对话，不领任务。行情、提醒、喝水、记事仍在本机。中台没开时气泡会说明，数字人照常。旧的设备令牌会在下一句对话时按客户端会话重新登记。

对接 OpenClaw `main`（小二）时改 `.env`：

- `AI_MOCK_MODE=false`
- `STEWARD_BACKEND=openclaw`
- `OPENCLAW_AGENT_ID=main`（默认；token 空则读 `~/.openclaw/.env`）
- `QUOTE_SOURCE=tencent` 拉真实指数

维护面板：右键数字人 → 维护面板，或打开 `http://127.0.0.1:8765/overlay/maintain.html`。姿态动作、日程、提醒、记事都在这个窗口。

今日记事：右侧面板「记事」读写本机 Obsidian 日记（默认 `expe/myKW/1.Everyday/{YYYY-MM-DD}.md`，与 DesktopTicker 相同）。库不可写时回退到 `data/diary/`。
