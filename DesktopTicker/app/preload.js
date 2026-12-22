const { contextBridge, ipcRenderer } = require('electron')

contextBridge.exposeInMainWorld('desktopTicker', {
  platform: process.platform,
  minimize: () => ipcRenderer.invoke('window:minimize'),
  close: () => ipcRenderer.invoke('window:close')
})
