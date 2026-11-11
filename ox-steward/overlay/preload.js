const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("oxDesktop", {
  setIgnoreMouse: (ignore) => ipcRenderer.send("set-ignore-mouse-events", ignore),
  move: (x, y) => {
    if (!Number.isFinite(x) || !Number.isFinite(y)) return;
    ipcRenderer.send("move", x, y);
  },
  log: (line) => ipcRenderer.send("overlay-log", String(line).slice(0, 500)),
  resize: (open) => ipcRenderer.send("resize", open),
  setFocusable: (focusable) => ipcRenderer.send("set-focusable", focusable),
  workArea: () => ipcRenderer.invoke("work-area"),
  setAlwaysOnTop: (enabled) => ipcRenderer.send("set-always-on-top", enabled),
  setImeComposing: (on) => ipcRenderer.send("set-ime-composing", on),
  openMaintain: () => ipcRenderer.send("open-maintain"),
  quit: () => ipcRenderer.send("quit"),
  syncRuntime: (payload) => ipcRenderer.send("runtime-sync", payload),
  onRuntime: (cb) => {
    ipcRenderer.removeAllListeners("runtime-sync");
    ipcRenderer.on("runtime-sync", (_event, payload) => cb(payload));
  },
});
