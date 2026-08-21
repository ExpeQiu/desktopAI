# 桌面小牛 ox-steward

始终置顶的桌面数字人。背后是场景合同主控：可接 OpenClaw / Hermes-agent / 直连 LLM，并带行情订阅、本地提醒与 **Obsidian 今日记事**。右键可开**维护面板**（形象、场景、日志）。

整点 / 半点会走到屏幕中间，面对你说：「主人，该喝水了～！」维护面板「提醒」页可立即演示。

架构：**模板 2**（参考 `/Volumes/Lexar/git/03T/TPDHermes`）。壳是 Electron 透明层，不是 Next。

```bash
cd ox-steward
./scripts/start.sh      # 后端 + 悬浮数字人
./scripts/stop.sh
./scripts/verify.sh     # Mock 验收
./scripts/package-dmg.sh  # 打 Mac 安装包
```

本地安装：打开 `dist/OxSteward-0.1.0-arm64.dmg`，把「桌面小牛」拖到「应用程序」。若系统提示未验证开发者，右键图标 → 打开。数据在 `~/Library/Application Support/ox-steward`。

默认 `AI_MOCK_MODE=true`。对接 OpenClaw `main`（小二）时改 `.env`：

- `AI_MOCK_MODE=false`
- `STEWARD_BACKEND=openclaw`
- `OPENCLAW_AGENT_ID=main`（默认；token 空则读 `~/.openclaw/.env`）
- `QUOTE_SOURCE=tencent` 拉真实指数

维护面板：右键数字人 → 维护面板，或打开 `http://127.0.0.1:8765/overlay/maintain.html`。

今日记事：右侧面板「记事」读写本机 Obsidian 日记（默认 `expe/myKW/1.Everyday/{YYYY-MM-DD}.md`，与 DesktopTicker 相同）。库不可写时回退到 `data/diary/`。
