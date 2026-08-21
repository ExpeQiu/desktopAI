const { app, BrowserWindow, ipcMain, screen, dialog } = require("electron");
const { spawn } = require("child_process");
const fs = require("fs");
const http = require("http");
const path = require("path");

let win;
let maintainWin;
let alwaysOnTop = true;
let backendProc = null;
let backendOwned = false;
const PET = { w: 300, h: 380 };
const OPEN = { w: 640, h: 560 };

function overlayPort() {
  return process.env.PORT || "8765";
}

function overlayUrl(page) {
  return `http://127.0.0.1:${overlayPort()}/overlay/${page}`;
}

function logDir() {
  if (app.isPackaged) {
    return path.join(app.getPath("userData"), "logs");
  }
  return path.join(__dirname, "..", "logs");
}

function logOverlay(line) {
  const dir = logDir();
  fs.mkdirSync(dir, { recursive: true });
  fs.appendFileSync(path.join(dir, "ox-overlay.log"), `[${new Date().toISOString()}] ${line}\n`);
}

function bundleRoot() {
  return path.join(process.resourcesPath, "bundle");
}

function backendBin() {
  return path.join(process.resourcesPath, "ox-backend", "ox-backend");
}

function pingHealth() {
  const port = overlayPort();
  return new Promise((resolve) => {
    const req = http.get(
      { host: "127.0.0.1", port, path: "/health", timeout: 800 },
      (res) => {
        res.resume();
        resolve(res.statusCode === 200);
      },
    );
    req.on("error", () => resolve(false));
    req.on("timeout", () => {
      req.destroy();
      resolve(false);
    });
  });
}

async function waitHealth(tries = 80) {
  for (let i = 0; i < tries; i += 1) {
    if (await pingHealth()) return true;
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  return false;
}

function startBackend() {
  const userData = app.getPath("userData");
  const envExample = path.join(bundleRoot(), ".env.example");
  const destEnv = path.join(userData, ".env");
  fs.mkdirSync(path.join(userData, "data"), { recursive: true });
  fs.mkdirSync(path.join(userData, "logs"), { recursive: true });
  if (!fs.existsSync(destEnv) && fs.existsSync(envExample)) {
    fs.copyFileSync(envExample, destEnv);
  }
  const bin = backendBin();
  if (!fs.existsSync(bin)) {
    throw new Error(`找不到内置后端: ${bin}`);
  }
  try {
    fs.chmodSync(bin, 0o755);
  } catch (_) {
    /* ignore */
  }
  const logFd = fs.openSync(path.join(userData, "logs", "ox-backend.log"), "a");
  backendProc = spawn(bin, [], {
    env: {
      ...process.env,
      OX_ROOT: bundleRoot(),
      OX_DATA_DIR: userData,
      HOST: "127.0.0.1",
      PORT: overlayPort(),
      PYTHONUNBUFFERED: "1",
    },
    stdio: ["ignore", logFd, logFd],
  });
  backendOwned = true;
  backendProc.on("exit", (code, signal) => {
    logOverlay(`backend exit code=${code} signal=${signal}`);
    backendOwned = false;
  });
  logOverlay(`spawn backend ${bin}`);
}

async function ensureBackend() {
  if (!app.isPackaged) return;
  if (await pingHealth()) {
    logOverlay("reuse existing backend");
    return;
  }
  startBackend();
  const ok = await waitHealth();
  if (!ok) {
    throw new Error("后端启动超时，见 ~/Library/Application Support/ox-steward/logs/ox-backend.log");
  }
}

function stopBackend() {
  if (!backendOwned || !backendProc || backendProc.killed) return;
  backendProc.kill("SIGTERM");
  backendOwned = false;
}

function createWindow() {
  if (process.platform === "darwin") {
    app.dock.hide();
  }
  const area = screen.getPrimaryDisplay().workArea;
  win = new BrowserWindow({
    width: PET.w,
    height: PET.h,
    x: area.x + Math.max(40, area.width - PET.w - 80),
    y: area.y + Math.max(40, area.height - PET.h - 40),
    frame: false,
    transparent: true,
    backgroundColor: "#00000000",
    alwaysOnTop: true,
    hasShadow: false,
    skipTaskbar: true,
    resizable: false,
    fullscreenable: false,
    minimizable: false,
    maximizable: false,
    focusable: false,
    acceptFirstMouse: true,
    roundedCorners: false,
    type: process.platform === "darwin" ? "panel" : undefined,
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });
  win.setAlwaysOnTop(true, "screen-saver", 1);
  win.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  win.setIgnoreMouseEvents(true, { forward: true });
  const pin = () => {
    if (!win || win.isDestroyed()) return;
    if (alwaysOnTop) {
      win.setAlwaysOnTop(true, "screen-saver", 1);
      win.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
    } else {
      win.setAlwaysOnTop(false);
    }
  };
  win.on("blur", pin);
  win.on("hide", () => {
    win.showInactive();
    pin();
  });
  setInterval(pin, 4000);
  win.loadURL(overlayUrl(""));
}

function createMaintainWindow() {
  if (maintainWin && !maintainWin.isDestroyed()) {
    maintainWin.show();
    maintainWin.focus();
    return;
  }
  if (process.platform === "darwin") {
    app.dock.show();
  }
  maintainWin = new BrowserWindow({
    width: 980,
    height: 720,
    minWidth: 800,
    minHeight: 560,
    title: "数字人维护面板",
    backgroundColor: "#071912",
    transparent: false,
    hasShadow: true,
    show: false,
    alwaysOnTop: true,
    skipTaskbar: false,
    focusable: true,
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });
  maintainWin.setAlwaysOnTop(true, "floating");
  maintainWin.setIgnoreMouseEvents(false);
  maintainWin.center();
  maintainWin.once("ready-to-show", () => {
    maintainWin.show();
    maintainWin.focus();
  });
  maintainWin.webContents.on("did-fail-load", (_e, code, desc, url) => {
    logOverlay(`maintain did-fail-load ${code} ${desc} ${url}`);
  });
  const html = path.join(__dirname, "renderer", "maintain.html");
  maintainWin.loadFile(html, { query: { port: overlayPort() } }).catch((err) => {
    logOverlay(`maintain loadFile failed ${err}`);
    maintainWin.loadURL(overlayUrl("maintain.html"));
  });
  maintainWin.on("closed", () => {
    maintainWin = null;
    if (process.platform === "darwin") {
      app.dock.hide();
    }
  });
}

if (app.isPackaged) {
  app.setPath("userData", path.join(app.getPath("appData"), "ox-steward"));
}

app.whenReady().then(async () => {
  try {
    await ensureBackend();
  } catch (err) {
    logOverlay(`ensureBackend failed ${err}`);
    dialog.showErrorBox("桌面小牛", String(err && err.message ? err.message : err));
    app.quit();
    return;
  }
  createWindow();
});

ipcMain.handle("work-area", () => screen.getPrimaryDisplay().workArea);

ipcMain.on("move", (_event, x, y) => {
  if (!win) return;
  win.setPosition(Math.round(x), Math.round(y), false);
});

ipcMain.on("resize", (_event, open) => {
  if (!win) return;
  const size = open ? OPEN : PET;
  win.setSize(size.w, size.h, false);
});

ipcMain.on("set-focusable", (_event, focusable) => {
  if (!win) return;
  win.setFocusable(Boolean(focusable));
  if (focusable) win.focus();
});

ipcMain.on("set-ignore-mouse-events", (event, ignore) => {
  const target = BrowserWindow.fromWebContents(event.sender);
  if (!target) return;
  if (ignore) target.setIgnoreMouseEvents(true, { forward: true });
  else target.setIgnoreMouseEvents(false);
});

ipcMain.on("set-always-on-top", (_event, enabled) => {
  alwaysOnTop = Boolean(enabled);
  if (!win || win.isDestroyed()) return;
  if (alwaysOnTop) {
    win.setAlwaysOnTop(true, "screen-saver", 1);
    win.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  } else {
    win.setAlwaysOnTop(false);
  }
});

ipcMain.on("open-maintain", () => createMaintainWindow());

ipcMain.on("quit", () => app.quit());

app.on("before-quit", () => stopBackend());
app.on("window-all-closed", () => app.quit());
