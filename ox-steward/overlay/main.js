const { app, BrowserWindow, ipcMain, screen } = require("electron");
const path = require("path");

let win;
let maintainWin;
let alwaysOnTop = true;
const PET = { w: 300, h: 380 };
const OPEN = { w: 640, h: 460 };

function overlayPort() {
  return process.env.PORT || "8765";
}

function overlayUrl(page) {
  return `http://127.0.0.1:${overlayPort()}/overlay/${page}`;
}

function logOverlay(line) {
  const fs = require("fs");
  const logDir = path.join(__dirname, "..", "logs");
  fs.mkdirSync(logDir, { recursive: true });
  fs.appendFileSync(path.join(logDir, "ox-overlay.log"), `[${new Date().toISOString()}] ${line}\n`);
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

app.whenReady().then(createWindow);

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

app.on("window-all-closed", () => app.quit());
