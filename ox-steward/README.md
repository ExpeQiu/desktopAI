# 桌面小牛 ox-steward

始终置顶的桌面数字人。背后是场景合同主控：可接 OpenClaw / Hermes-agent / 直连 LLM，并带行情订阅、本地提醒与 **Obsidian 今日记事**。右键只有**维护面板**和**退出**；姿态、日程、记事都在维护面板里。

整点 / 半点会走到屏幕中间，面对你说：「主人，该喝水了～！」维护面板「提醒」页可立即演示。

架构：**模板 2**（参考 `/Volumes/Lexar/git/03T/TPDHermes`）。壳是 Electron 透明层，不是 Next。

```bash
cd ox-steward
./scripts/start.sh      # 后端 + 悬浮数字人
./scripts/stop.sh
./scripts/verify.sh     # Mock 验收
./scripts/package-dmg.sh  # 打 Mac 安装包
```

本地安装：打开 `dist/OxSteward-0.1.1-arm64.dmg`，把「桌面小牛」拖到「应用程序」。若系统提示未验证开发者，右键图标 → 打开。请从「应用程序」打开，不要打开仍挂载的旧 DMG 卷「桌面小牛」。

数据目录有两套，重装 `.app` 本身不会清它们，但换启动方式会读到另一套空目录：

| 启动方式 | 配置 / 日程 / 周期提醒 | 记事 |
|---|---|---|
| 应用程序里的「桌面小牛」 | `~/Library/Application Support/ox-steward/`（`.env` + `data/*.json`） | 默认 Obsidian Everyday；写不了则 `…/ox-steward/data/diary/` |
| `./scripts/start.sh` 开发态 | 仓库内 `ox-steward/.env` 与 `ox-steward/data/` | 同上 vault；回退是仓库 `data/diary/` |

维护面板「概览」会显示当前进程实际在用的数据目录。

默认 `AI_MOCK_MODE=true`。对接 OpenClaw `main`（小二）时改 `.env`：

- `AI_MOCK_MODE=false`
- `STEWARD_BACKEND=openclaw`
- `OPENCLAW_AGENT_ID=main`（默认；token 空则读 `~/.openclaw/.env`）
- `QUOTE_SOURCE=tencent` 拉真实指数

维护面板：右键数字人 → 维护面板，或打开 `http://127.0.0.1:8765/overlay/maintain.html`。姿态动作、日程、提醒、记事都在这个窗口。

今日记事：右侧面板「记事」读写本机 Obsidian 日记（默认 `expe/myKW/1.Everyday/{YYYY-MM-DD}.md`，与 DesktopTicker 相同）。库不可写时回退到 `data/diary/`。
