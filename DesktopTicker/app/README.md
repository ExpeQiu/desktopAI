# DesktopTicker UI

`app` 是 DesktopTicker 的桌面外壳和 UI 层。

- `main.js` 负责 Electron 窗口生命周期。
- `preload.js` 只暴露窗口控制能力。
- `renderer/` 承载设计方案 A 的页面、样式和交互。
- `renderer/desktop-ticker.js` 通过 `kernelClient` 连接工作台数据。当前使用演示数据，接入 `ox-steward` 时替换这里的适配方法即可。
