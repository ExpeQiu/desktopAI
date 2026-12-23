const { contextBridge, ipcRenderer } = require('electron')

contextBridge.exposeInMainWorld('desktopTicker', {
  platform: process.platform,
  port: Number(process.env.PORT || 8765),
  minimize: () => ipcRenderer.invoke('window:minimize'),
  close: () => ipcRenderer.invoke('window:close'),
  openMaintain: () => ipcRenderer.invoke('window:maintain')
})
