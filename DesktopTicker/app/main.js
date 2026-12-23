const { app, BrowserWindow, ipcMain, screen } = require('electron')
const path = require('node:path')
const { spawn } = require('node:child_process')
const http = require('node:http')

let backend
let mainWindow
let maintainWindow
let displayWatchBound = false
const root = path.join(__dirname, '..')
const port = Number(process.env.PORT || 8765)
const DOCK_WIDTH = 440
const DOCK_MIN_WIDTH = 360
const DOCK_MAX_WIDTH = 520
const WORK_AREA_RESERVE = 960

function health() {
  return new Promise(resolve => {
    const req = http.get(`http://127.0.0.1:${port}/health`, res => { res.resume(); resolve(res.statusCode === 200) })
    req.on('error', () => resolve(false))
    req.setTimeout(700, () => { req.destroy(); resolve(false) })
  })
}

async function waitHealth() {
  for (let i = 0; i < 60; i += 1) {
    if (await health()) return true
    await new Promise(resolve => setTimeout(resolve, 250))
  }
  return false
}

async function startBackend() {
  if (await health()) return
  const python = process.env.PYTHON || 'python3'
  backend = spawn(python, ['-m', 'uvicorn', 'backend.main:app', '--host', '127.0.0.1', '--port', String(port)], {
    cwd: root,
    env: { ...process.env, PYTHONPATH: root, OX_STORE: process.env.OX_STORE || 'sqlite' },
    stdio: 'inherit'
  })
  if (!await waitHealth()) throw new Error('DesktopTicker 后端启动失败')
}

function dockBounds(preferredWidth = DOCK_WIDTH) {
  const area = screen.getPrimaryDisplay().workArea
  const maxWidth = Math.min(DOCK_MAX_WIDTH, Math.max(DOCK_MIN_WIDTH, area.width - WORK_AREA_RESERVE))
  const width = Math.min(Math.max(preferredWidth, DOCK_MIN_WIDTH), maxWidth)
  return { x: area.x, y: area.y, width, height: area.height, maxWidth }
}

function pinDock(window) {
  if (!window || window.isDestroyed()) return
  // NSNormalWindowLevel 为 0；-1 高于桌面图标，低于其他应用窗口
  window.setAlwaysOnTop(true, 'normal', -1)
  window.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: false })
}

function dockWindow(window, preferredWidth) {
  if (!window || window.isDestroyed()) return
  const current = window.getBounds()
  const bounds = dockBounds(preferredWidth || current.width)
  window.setMaximumSize(bounds.maxWidth, bounds.height)
  window.setBounds({ x: bounds.x, y: bounds.y, width: bounds.width, height: bounds.height })
  pinDock(window)
}

function createWindow() {
  const bounds = dockBounds()
  mainWindow = new BrowserWindow({
    x: bounds.x, y: bounds.y, width: bounds.width, height: bounds.height,
    minWidth: DOCK_MIN_WIDTH, maxWidth: bounds.maxWidth, minHeight: 640,
    frame: false, alwaysOnTop: false, resizable: true, maximizable: false, fullscreenable: false,
    title: 'DesktopTicker · 桌面小牛', backgroundColor: '#eef2f1',
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, nodeIntegration: false }
  })
  pinDock(mainWindow)
  mainWindow.loadFile(path.join(__dirname, 'renderer', 'desktop-ticker.html'))
  mainWindow.webContents.on('did-finish-load', () => {
    const current = mainWindow.getBounds()
    console.log(`dock ${current.x},${current.y} ${current.width}x${current.height}`)
    pinDock(mainWindow)
  })
  mainWindow.on('moved', () => {
    if (!mainWindow || mainWindow.isDestroyed()) return
    const area = screen.getPrimaryDisplay().workArea
    const current = mainWindow.getBounds()
    if (current.x !== area.x || current.y !== area.y) {
      mainWindow.setPosition(area.x, area.y)
    }
  })
  mainWindow.on('resized', () => {
    if (!mainWindow || mainWindow.isDestroyed()) return
    const current = mainWindow.getBounds()
    const boundsNow = dockBounds(current.width)
    if (current.x !== boundsNow.x || current.y !== boundsNow.y || current.height !== boundsNow.height || current.width > boundsNow.maxWidth) {
      mainWindow.setBounds({ x: boundsNow.x, y: boundsNow.y, width: Math.min(current.width, boundsNow.maxWidth), height: boundsNow.height })
    }
  })
  if (!displayWatchBound) {
    displayWatchBound = true
    screen.on('display-metrics-changed', () => dockWindow(mainWindow))
  }
}

function openMaintainWindow() {
  if (maintainWindow && !maintainWindow.isDestroyed()) {
    maintainWindow.show()
    maintainWindow.focus()
    return
  }
  maintainWindow = new BrowserWindow({
    width: 980,
    height: 720,
    minWidth: 800,
    minHeight: 560,
    title: '桌面小牛维护面板',
    backgroundColor: '#071912',
    show: false,
    webPreferences: { contextIsolation: true }
  })
  maintainWindow.once('ready-to-show', () => {
    maintainWindow.show()
    maintainWindow.focus()
  })
  maintainWindow.loadURL(`http://127.0.0.1:${port}/overlay/maintain.html`)
  maintainWindow.on('closed', () => { maintainWindow = null })
}

ipcMain.handle('window:minimize', event => BrowserWindow.fromWebContents(event.sender)?.minimize())
ipcMain.handle('window:close', event => BrowserWindow.fromWebContents(event.sender)?.close())
ipcMain.handle('window:maintain', () => openMaintainWindow())

app.whenReady().then(async () => {
  try { await startBackend(); createWindow() } catch (error) { console.error(error); app.quit() }
  app.on('activate', () => { if (BrowserWindow.getAllWindows().length === 0) createWindow() })
})
app.on('before-quit', () => { if (backend && !backend.killed) backend.kill('SIGTERM') })
app.on('window-all-closed', () => { if (process.platform !== 'darwin') app.quit() })
