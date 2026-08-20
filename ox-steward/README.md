# 桌面小牛 ox-steward

始终置顶的桌面数字人。背后是场景合同主控：可接 OpenClaw / Hermes-agent / 直连 LLM，并带行情订阅与本地提醒。右键可开**维护面板**（形象、场景、日志）。

整点 / 半点会走到屏幕中间，面对你说：「主人，该喝水了～！」维护面板「提醒」页可立即演示。

架构：**模板 2**（参考 `/Volumes/Lexar/git/03T/TPDHermes`）。壳是 Electron 透明层，不是 Next。

```bash
cd ox-steward
./scripts/start.sh      # 后端 + 悬浮数字人
./scripts/stop.sh
./scripts/verify.sh     # Mock 验收
```

默认 `AI_MOCK_MODE=true`。改 `.env`：

- `STEWARD_BACKEND=openclaw|hermes|llm`
- `QUOTE_SOURCE=tencent` 拉真实指数

维护面板：右键数字人 → 维护面板，或打开 `http://127.0.0.1:8765/overlay/maintain.html`。
