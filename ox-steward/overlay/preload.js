const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("oxDesktop", {
  setIgnoreMouse: (ignore) => ipcRenderer.send("set-ignore-mouse-events", ignore),
  move: (x, y) => ipcRenderer.send("move", x, y),
  resize: (open) => ipcRenderer.send("resize", open),
  setFocusable: (focusable) => ipcRenderer.send("set-focusable", focusable),
  workArea: () => ipcRenderer.invoke("work-area"),
  setAlwaysOnTop: (enabled) => ipcRenderer.send("set-always-on-top", enabled),
  openMaintain: () => ipcRenderer.send("open-maintain"),
  quit: () => ipcRenderer.send("quit"),
});
