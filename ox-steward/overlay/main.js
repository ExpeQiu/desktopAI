const { app, BrowserWindow, ipcMain, screen, dialog, session } = require("electron");
const { execSync, spawn } = require("child_process");
const fs = require("fs");
const http = require("http");
const path = require("path");

let win;
let maintainWin;
let alwaysOnTop = true;
let panelOpen = false;
let imeComposing = false;
let backendProc = null;
let backendOwned = false;
const PET = { w: 300, h: 380 };
const OPEN = { w: 640, h: 640 };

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

function freePort(port) {
  try {
        const out = execSync(`/usr/sbin/lsof -tiTCP:${port} -sTCP:LISTEN`, { encoding: "utf8" }).trim();
    if (!out) return;
    for (const pid of out.split(/\s+/)) {
      if (!pid || pid === String(process.pid)) continue;
      try {
        process.kill(Number(pid), "SIGKILL");
      } catch (_) {
        /* ignore */
      }
    }
  } catch (_) {
    /* nothing listening */
  }
}

async function ensureBackend() {
  if (!app.isPackaged) return;
  freePort(overlayPort());
  await new Promise((resolve) => setTimeout(resolve, 300));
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

function pinLevel() {
  // screen-saver 高于 macOS 输入法候选框；打字时降到 floating，组字时先关掉置顶
  if (imeComposing) return null;
  return panelOpen ? "floating" : "screen-saver";
}

function pin() {
  if (!win || win.isDestroyed()) return;
  const level = pinLevel();
  if (!alwaysOnTop || !level) {
    win.setAlwaysOnTop(false);
    return;
  }
  win.setAlwaysOnTop(true, level, 1);
  win.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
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
  pin();
  win.setIgnoreMouseEvents(true, { forward: true });
  win.on("blur", pin);
  win.on("hide", () => {
    win.showInactive();
    pin();
  });
  setInterval(pin, 4000);
  if (app.isPackaged) {
    const html = path.join(__dirname, "renderer", "index.html");
    logOverlay(`load overlay file ${html}`);
    win.loadFile(html, { query: { port: overlayPort() } });
  } else {
    logOverlay(`load overlay url ${overlayUrl("")}`);
    win.loadURL(overlayUrl(""));
  }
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
  maintainWin.loadURL(overlayUrl("maintain.html")).catch((err) => {
    logOverlay(`maintain loadURL failed ${err}`);
    maintainWin.loadFile(html, { query: { port: overlayPort() } });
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
    await session.defaultSession.clearCache();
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

function windowCoord(value) {
  const n = Math.round(Number(value));
  // setPosition 只接受 int32。NaN、Infinity 在这里是 number，
  // Electron 转换失败时文案停在 "conversion failure from"，并弹出主进程错误窗。
  if (!Number.isSafeInteger(n) || n < -2147483648 || n > 2147483647) return null;
  return n;
}

ipcMain.on("move", (_event, x, y) => {
  if (!win || win.isDestroyed()) return;
  const px = windowCoord(x);
  const py = windowCoord(y);
  if (px === null || py === null) {
    logOverlay(`move ignored x=${x} y=${y}`);
    return;
  }
  try {
    win.setPosition(px, py, false);
  } catch (err) {
    logOverlay(`setPosition failed x=${px} y=${py} ${err}`);
  }
});

ipcMain.on("resize", (_event, open) => {
  if (!win) return;
  const size = open ? OPEN : PET;
  win.setSize(size.w, size.h, false);
});

ipcMain.on("set-focusable", (_event, focusable) => {
  if (!win) return;
  const open = Boolean(focusable);
  const levelChanged = panelOpen !== open;
  panelOpen = open;
  if (!open) imeComposing = false;
  win.setFocusable(open);
  pin();
  if (open) win.focus();
  if (levelChanged) logOverlay(`pin level=${pinLevel() || "off"} panelOpen=${panelOpen}`);
});

ipcMain.on("set-ignore-mouse-events", (event, ignore) => {
  const target = BrowserWindow.fromWebContents(event.sender);
  if (!target) return;
  if (ignore) target.setIgnoreMouseEvents(true, { forward: true });
  else target.setIgnoreMouseEvents(false);
});

ipcMain.on("set-always-on-top", (_event, enabled) => {
  alwaysOnTop = Boolean(enabled);
  pin();
});

ipcMain.on("set-ime-composing", (_event, on) => {
  const next = Boolean(on);
  if (imeComposing === next) return;
  imeComposing = next;
  pin();
  logOverlay(`ime composing=${imeComposing} pin=${pinLevel() || "off"}`);
});

ipcMain.on("open-maintain", () => createMaintainWindow());

ipcMain.on("runtime-sync", (_event, payload) => {
  const pose = payload && payload.pose_action;
  logOverlay(`runtime-sync pose=${pose || "-"}`);
  if (win && !win.isDestroyed()) win.webContents.send("runtime-sync", payload);
});

ipcMain.on("overlay-log", (_event, line) => {
  logOverlay(`renderer ${String(line).slice(0, 500)}`);
});

ipcMain.on("quit", () => app.quit());

app.on("before-quit", () => stopBackend());
app.on("window-all-closed", () => app.quit());
