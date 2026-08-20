const API = "";
const pet = document.getElementById("pet");
const oxWrap = document.getElementById("oxWrap");
const chatPanel = document.getElementById("chatPanel");
const menu = document.getElementById("menu");
const messagesEl = document.getElementById("messages");
const desktop = window.oxDesktop;

const PET_W = 300;
const PET_H = 380;
let area = { x: 0, y: 0, width: window.screen.availWidth, height: window.screen.availHeight };
let winX = Math.max(40, area.width - PET_W - 80);
let winY = Math.max(40, area.height - PET_H - 40);
let dir = 1;
let speed = 1.2;
let walkWanted = false;
let walking = false;
let dragging = false;
let dragOff = { x: 0, y: 0 };
let conversationId = null;
let quoteTimer = null;
let quoteInterval = 5000;
let panelOpen = false;
let waterRemind = true;
let scripted = null;
let cueTimer = null;
let cuePollTimer = null;
let headCard = null;
let alwaysShowHead = true;
let headPollTimer = null;
const speech = document.getElementById("speech");
const speechText = document.getElementById("speechText");
const WATER_TEXT = "主人，该喝水了～！";
const oxImg = document.querySelector(".ox-img");
let avatarFile = "digital-human.png";
let poseSet = null;
let poseIndex = 0;
let poseMode = "idle";
let lastPoseAt = 0;

function poseBase(file) {
  return String(file || "digital-human.png").replace(/\.[^.]+$/, "");
}

function probeImage(src) {
  return new Promise((resolve) => {
    const img = new Image();
    img.onload = () => resolve(true);
    img.onerror = () => resolve(false);
    img.src = src;
  });
}

function setPoseSrc(src) {
  if (!oxImg || !src) return;
  if (oxImg.getAttribute("data-pose") === src) return;
  oxImg.setAttribute("data-pose", src);
  oxImg.src = src;
}

function setPoseMode(mode) {
  poseMode = mode;
  oxWrap.classList.toggle("posed", Boolean(poseSet));
  oxWrap.classList.toggle("front-pose", Boolean(poseSet) && mode === "front");
  if (!poseSet) {
    setPoseSrc(`./assets/${avatarFile}`);
    return;
  }
  if (mode === "front") setPoseSrc(poseSet.front);
  else if (mode === "turn") setPoseSrc(poseSet.turn);
  else setPoseSrc(poseSet.walk[poseIndex % poseSet.walk.length]);
}

function tickWalkPose(moveSpeed) {
  if (!poseSet || !walking || poseMode === "front" || poseMode === "turn") return;
  const now = performance.now();
  const sp = Math.max(Number(moveSpeed) || speed, 0.7);
  const interval = Math.max(88, 210 / sp);
  if (now - lastPoseAt < interval) return;
  lastPoseAt = now;
  poseIndex = (poseIndex + 1) % poseSet.walk.length;
  poseMode = "walk";
  setPoseSrc(poseSet.walk[poseIndex]);
  oxWrap.classList.toggle("step", poseIndex % 2 === 0);
}

async function loadPoseSet(file) {
  avatarFile = file || "digital-human.png";
  const base = poseBase(avatarFile);
  const walk = [1, 2, 3, 4].map((i) => `./assets/${base}-walk-${i}.png`);
  const ready = await probeImage(walk[0]);
  if (!ready) {
    poseSet = null;
    oxWrap.classList.remove("posed", "step", "front-pose");
    setPoseSrc(`./assets/${avatarFile}`);
    return;
  }
  poseSet = {
    walk,
    front: `./assets/${base}-front.png`,
    turn: `./assets/${base}-turn.png`,
  };
  walk.concat([poseSet.front, poseSet.turn]).forEach((src) => {
    const img = new Image();
    img.src = src;
  });
  oxWrap.classList.add("posed");
  setPoseMode(walking ? "walk" : "idle");
}

function interacting() {
  return panelOpen || !menu.classList.contains("hidden") || dragging || Boolean(scripted);
}

function setIgnore(ignore) {
  if (desktop) desktop.setIgnoreMouse(ignore);
}

function applyPos() {
  if (desktop) desktop.move(winX, winY);
  if (!oxWrap.classList.contains("facing")) {
    oxWrap.classList.toggle("left", dir < 0);
  }
  oxWrap.classList.toggle("idle", !walking);
  try {
    localStorage.setItem("ox-stay", JSON.stringify({ x: winX, y: winY, walkWanted }));
  } catch (_err) {
    /* ignore */
  }
}

function syncWalkMenu() {
  const btn = document.querySelector('[data-action="pause"]');
  if (btn) btn.textContent = walkWanted ? "停留原地" : "开始走动";
}

function setWalkWanted(on) {
  walkWanted = on;
  walking = walkWanted && !panelOpen && !dragging && !scripted;
  oxWrap.classList.toggle("idle", !walking);
  if (walking) setPoseMode("walk");
  else if (poseMode === "walk") setPoseMode("idle");
  syncWalkMenu();
}

async function initArea() {
  if (desktop && desktop.workArea) {
    area = await desktop.workArea();
  }
  let restored = null;
  try {
    restored = JSON.parse(localStorage.getItem("ox-stay") || "null");
  } catch (_err) {
    restored = null;
  }
  if (restored && Number.isFinite(restored.x) && Number.isFinite(restored.y)) {
    winX = restored.x;
    winY = restored.y;
    setWalkWanted(Boolean(restored.walkWanted));
  } else {
    winX = area.x + Math.max(40, area.width - PET_W - 80);
    winY = area.y + Math.max(40, area.height - PET_H - 40);
    setWalkWanted(false);
  }
  applyPos();
}

function screenCenter() {
  return {
    x: area.x + Math.max(8, (area.width - PET_W) / 2),
    y: area.y + Math.max(8, (area.height - PET_H) / 2),
  };
}

function hideSpeech() {
  speech.classList.add("hidden");
  speech.classList.remove("show");
  oxWrap.classList.remove("speaking");
}

function showSpeech(text) {
  speechText.textContent = text || WATER_TEXT;
  speech.classList.remove("hidden");
  speech.classList.add("show");
  oxWrap.classList.add("speaking");
  setIgnore(false);
}

function clearCueTimers() {
  if (cueTimer) {
    clearTimeout(cueTimer);
    cueTimer = null;
  }
}

function finishCue() {
  clearCueTimers();
  hideSpeech();
  oxWrap.classList.remove("facing", "speaking");
  scripted = null;
  walking = walkWanted && !panelOpen && !dragging;
  oxWrap.classList.toggle("idle", !walking);
  setPoseMode(walking ? "walk" : "idle");
  applyPos();
  if (alwaysShowHead) showTicker();
  if (!interacting()) setIgnore(true);
}

function beginReturn() {
  if (!scripted) return;
  if (dragging || panelOpen) {
    finishCue();
    return;
  }
  clearCueTimers();
  hideSpeech();
  oxWrap.classList.remove("facing", "speaking");
  const homeX = scripted.homeX;
  const homeY = scripted.homeY;
  if (!Number.isFinite(homeX) || !Number.isFinite(homeY)) {
    finishCue();
    return;
  }
  if (Math.hypot(homeX - winX, homeY - winY) <= 4) {
    winX = homeX;
    winY = homeY;
    finishCue();
    return;
  }
  scripted.phase = "return";
  scripted.targetX = homeX;
  scripted.targetY = homeY;
  dir = homeX >= winX ? 1 : -1;
  walking = true;
  oxWrap.classList.toggle("idle", false);
  oxWrap.classList.toggle("left", dir < 0);
  setPoseMode("walk");
}

function endCue() {
  finishCue();
}

function beginFaceAndSpeak() {
  if (!scripted) return;
  walking = false;
  oxWrap.classList.add("facing");
  oxWrap.classList.toggle("idle", true);
  setPoseMode("turn");
  applyPos();
  scripted.phase = "face";
  cueTimer = setTimeout(() => {
    if (!scripted) return;
    oxWrap.classList.remove("left");
    setPoseMode("front");
    showSpeech(scripted.text);
    scripted.phase = "speak";
    cueTimer = setTimeout(beginReturn, 8000);
  }, 420);
}

function playCue(cue) {
  if (!cue || dragging) return;
  if (scripted) return;
  if (panelOpen) return;
  if (!cue.demo && waterRemind === false && cue.kind === "water") return;
  const target = screenCenter();
  scripted = {
    id: cue.id || `water:${Date.now()}`,
    kind: cue.kind || "water",
    text: cue.text || WATER_TEXT,
    phase: "approach",
    targetX: target.x,
    targetY: target.y,
    homeX: winX,
    homeY: winY,
  };
  hideSpeech();
  pet.classList.remove("show-ticker");
  oxWrap.classList.remove("facing", "speaking");
  dir = target.x >= winX ? 1 : -1;
  walking = true;
  oxWrap.classList.toggle("idle", false);
  oxWrap.classList.toggle("left", dir < 0);
  setPoseMode("walk");
  setIgnore(false);
  fetch(`${API}/api/v1/cues/ack`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id: scripted.id }),
  }).catch(() => {});
}

async function pollCues() {
  if (scripted || panelOpen || dragging) return;
  try {
    const resp = await fetch(`${API}/api/v1/cues/due`);
    if (!resp.ok) return;
    const data = await resp.json();
    if (data && data.cue) playCue(data.cue);
  } catch (_err) {
    /* ignore */
  }
}

function startCuePoll() {
  if (cuePollTimer) clearInterval(cuePollTimer);
  cuePollTimer = setInterval(pollCues, 2000);
  pollCues();
}

function loop() {
  if (scripted && (scripted.phase === "approach" || scripted.phase === "return") && !dragging && !panelOpen) {
    const dx = scripted.targetX - winX;
    const dy = scripted.targetY - winY;
    const dist = Math.hypot(dx, dy);
    const step = Math.max(speed * 2.8, 3.6);
    if (dist <= step) {
      winX = scripted.targetX;
      winY = scripted.targetY;
      applyPos();
      if (scripted.phase === "return") finishCue();
      else beginFaceAndSpeak();
    } else {
      dir = dx >= 0 ? 1 : -1;
      walking = true;
      winX += (dx / dist) * step;
      winY += (dy / dist) * step;
      applyPos();
      tickWalkPose(step);
    }
  } else if (walking && !dragging && !panelOpen && !scripted) {
    winX += dir * speed;
    const minX = area.x + 8;
    const maxX = area.x + area.width - PET_W - 8;
    if (winX > maxX) dir = -1;
    if (winX < minX) dir = 1;
    applyPos();
    tickWalkPose(speed);
  }
  requestAnimationFrame(loop);
}

const ticker = document.getElementById("ticker");
let tickerHideTimer = null;

function showTicker() {
  if (scripted) return;
  if (tickerHideTimer) {
    clearTimeout(tickerHideTimer);
    tickerHideTimer = null;
  }
  pet.classList.add("show-ticker");
}

function hideTicker() {
  if (alwaysShowHead) return;
  if (interacting()) return;
  tickerHideTimer = setTimeout(() => {
    if (!pet.matches(":hover") && !ticker.matches(":hover")) {
      pet.classList.remove("show-ticker");
    }
  }, 180);
}

function hitEnter() {
  setIgnore(false);
  showTicker();
}

function maybeLeave(event) {
  const next = event.relatedTarget;
  if (next && next.closest && next.closest(".hit, #ticker, #pet")) return;
  if (interacting()) return;
  hideTicker();
  setIgnore(true);
}

document.querySelectorAll(".hit").forEach((node) => {
  node.addEventListener("mouseenter", hitEnter);
  node.addEventListener("mouseleave", maybeLeave);
});
ticker.addEventListener("mouseenter", hitEnter);
ticker.addEventListener("mouseleave", maybeLeave);
ticker.addEventListener("mousedown", (event) => event.stopPropagation());
ticker.addEventListener("click", (event) => {
  event.stopPropagation();
  if (event.target.closest("select")) return;
  if (event.target.closest("#headDone")) return;
  if (headCard && headCard.kind === "remind") openPanel("remind");
  else openPanel("chat");
});

pet.addEventListener("mousedown", (event) => {
  if (event.button !== 0) return;
  if (event.target.closest("#speech")) return;
  if (scripted) endCue();
  dragging = true;
  walking = false;
  pet.classList.add("dragging");
  dragOff = { x: event.screenX - winX, y: event.screenY - winY };
  setIgnore(false);
});

window.addEventListener("mousemove", (event) => {
  if (!dragging) return;
  winX = event.screenX - dragOff.x;
  winY = event.screenY - dragOff.y;
  applyPos();
});

window.addEventListener("mouseup", () => {
  if (!dragging) return;
  dragging = false;
  pet.classList.remove("dragging");
  walking = walkWanted && !panelOpen && !scripted;
  oxWrap.classList.toggle("idle", !walking);
  if (!interacting()) setIgnore(true);
});

pet.addEventListener("click", (event) => {
  if (event.target.closest("select")) return;
  if (event.target.closest("#speech")) return;
  if (dragging) return;
  if (scripted) return;
  openPanel("chat");
});

pet.addEventListener("contextmenu", (event) => {
  event.preventDefault();
  menu.style.left = `${Math.min(event.offsetX, 140)}px`;
  menu.style.top = `${Math.min(event.clientY, 200)}px`;
  menu.classList.remove("hidden");
  setIgnore(false);
});

document.addEventListener("click", (event) => {
  if (!event.target.closest("#menu")) menu.classList.add("hidden");
  if (!interacting()) setIgnore(true);
});

menu.addEventListener("click", (event) => {
  const action = event.target.dataset.action;
  menu.classList.add("hidden");
  if (action === "chat") openPanel("chat");
  if (action === "remind") openPanel("remind");
  if (action === "maintain") openMaintain();
  if (action === "pause") setWalkWanted(!walkWanted);
  if (action === "quit") quitApp();
});

function openPanel(tab) {
  if (scripted) endCue();
  panelOpen = true;
  walking = false;
  chatPanel.classList.remove("hidden");
  if (desktop) {
    desktop.resize(true);
    desktop.setFocusable(true);
  }
  switchTab(tab);
  setIgnore(false);
}

function closePanel() {
  panelOpen = false;
  chatPanel.classList.add("hidden");
  walking = walkWanted && !scripted;
  oxWrap.classList.toggle("idle", !walking);
  if (desktop) {
    desktop.resize(false);
    desktop.setFocusable(false);
  }
  setIgnore(true);
}

function switchTab(name) {
  document.querySelectorAll(".tab").forEach((btn) => {
    btn.classList.toggle("on", btn.dataset.tab === name);
  });
  document.querySelectorAll(".tab-body").forEach((el) => {
    el.classList.toggle("hidden", el.id !== `tab-${name}`);
  });
  if (name === "remind") loadReminders();
  if (name === "settings") loadHealth();
}

document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

document.getElementById("closeChat").addEventListener("click", closePanel);

function addMsg(role, text) {
  const div = document.createElement("div");
  div.className = `msg ${role}`;
  div.textContent = text;
  messagesEl.appendChild(div);
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

document.getElementById("chatForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = document.getElementById("chatInput");
  const text = input.value.trim();
  if (!text) return;
  input.value = "";
  addMsg("user", text);
  try {
    const resp = await fetch(`${API}/api/v1/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        user_message: text,
        scene_id: "auto",
        conversation_id: conversationId,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      addMsg("ox", data.detail?.error === "missing_context"
        ? `缺少上下文：${(data.detail.missing || []).join(", ")}`
        : (data.detail || "对话失败"));
      return;
    }
    conversationId = data.conversation_id;
    addMsg("ox", data.reply);
    refreshHead().catch(() => {});
    if (data.scene_id === "quote") refreshQuote();
    if (data.scene_id === "remind") loadReminders();
  } catch (err) {
    addMsg("ox", `连不上管家：${err.message}`);
  }
});

function paintQuote(q) {
  const up = Number(q.change) > 0;
  document.getElementById("headTitle").textContent = q.title || q.name;
  document.getElementById("headBadge").textContent = q.status || "行情";
  document.getElementById("headBadge").classList.toggle("closed", q.status !== "开盘");
  document.getElementById("quotePrice").textContent = Number(q.price).toFixed(2);
  document.getElementById("quoteArrow").textContent = up ? "▲" : "▼";
  document.getElementById("quoteChange").textContent =
    `${up ? "+" : ""}${Number(q.change).toFixed(2)} (${up ? "+" : ""}${Number(q.change_pct).toFixed(2)}%)`;
  ["quotePrice", "quoteArrow", "quoteChange"].forEach((id) => {
    document.getElementById(id).classList.toggle("up", up);
  });
  if (q.interval_sec) {
    ensureIntervalOption(q.interval_sec);
  }
}

async function refreshQuote() {
  const resp = await fetch(`${API}/api/v1/quotes`);
  if (!resp.ok) return;
  paintQuote(await resp.json());
}

function startQuoteTimer() {
  if (quoteTimer) clearInterval(quoteTimer);
  if (!headCard || headCard.mode !== "quote") return;
  quoteTimer = setInterval(refreshQuote, quoteInterval);
}

function paintHead(card) {
  headCard = card || {};
  alwaysShowHead = headCard.always_show !== false;
  ticker.classList.toggle("mode-quote", headCard.mode === "quote");
  document.getElementById("headTitle").textContent = headCard.title || "数字人";
  document.getElementById("headBadge").textContent = headCard.badge || "消息";
  document.getElementById("headBadge").classList.toggle("closed", headCard.kind === "idle");
  document.getElementById("headBody").textContent = headCard.body || "";
  document.getElementById("headQuoteRow").classList.toggle("hidden", headCard.mode !== "quote");
  const doneBtn = document.getElementById("headDone");
  doneBtn.classList.toggle("hidden", !headCard.completable);
  if (alwaysShowHead && !scripted) showTicker();
  if (headCard.mode === "quote") {
    refreshQuote().catch(() => {});
    startQuoteTimer();
  } else if (quoteTimer) {
    clearInterval(quoteTimer);
    quoteTimer = null;
  }
}

async function refreshHead() {
  const resp = await fetch(`${API}/api/v1/head`);
  if (!resp.ok) return;
  paintHead(await resp.json());
}

function startHeadPoll() {
  if (headPollTimer) clearInterval(headPollTimer);
  headPollTimer = setInterval(() => {
    refreshHead().catch(() => {});
  }, 15000);
}

document.getElementById("headDone").addEventListener("click", async (event) => {
  event.stopPropagation();
  if (!headCard || !headCard.completable) return;
  try {
    const resp = await fetch(`${API}/api/v1/head/complete`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ kind: headCard.kind, id: headCard.id || "" }),
    });
    if (!resp.ok) return;
    paintHead(await resp.json());
    if (headCard.kind !== "remind") return;
    loadReminders().catch(() => {});
  } catch (_err) {
    /* ignore */
  }
});

document.getElementById("intervalSelect").addEventListener("change", (event) => {
  quoteInterval = Number(event.target.value) * 1000;
  startQuoteTimer();
});

async function loadReminders() {
  const resp = await fetch(`${API}/api/v1/reminders`);
  const items = await resp.json();
  const ul = document.getElementById("remindList");
  ul.innerHTML = "";
  items.forEach((item) => {
    const li = document.createElement("li");
    li.innerHTML = `<span>${item.due_at.replace("T", " ").slice(0, 16)} ${item.title}</span>`;
    const btn = document.createElement("button");
    btn.textContent = "删";
    btn.addEventListener("click", async () => {
      await fetch(`${API}/api/v1/reminders/${item.id}`, { method: "DELETE" });
      loadReminders();
      refreshHead().catch(() => {});
    });
    li.appendChild(btn);
    ul.appendChild(li);
  });
}

document.getElementById("remindForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  await fetch(`${API}/api/v1/reminders`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      title: document.getElementById("remindTitle").value,
      due_at: document.getElementById("remindDue").value,
    }),
  });
  document.getElementById("remindTitle").value = "";
  loadReminders();
  refreshHead().catch(() => {});
});

async function loadHealth() {
  const resp = await fetch(`${API}/health`);
  const data = await resp.json();
  document.getElementById("backendName").textContent = data.backend;
  document.getElementById("mockFlag").textContent = data.ai_mock_mode;
  document.getElementById("sceneList").textContent = (data.scenes || []).join(", ");
}

function quitApp() {
  if (desktop) desktop.quit();
  else window.close();
}

function openMaintain() {
  if (desktop && desktop.openMaintain) {
    desktop.openMaintain();
    return;
  }
  window.open("/overlay/maintain.html", "ox-maintain");
}

function ensureIntervalOption(sec) {
  const sel = document.getElementById("intervalSelect");
  const val = String(sec);
  if (![...sel.options].some((opt) => opt.value === val)) {
    const opt = document.createElement("option");
    opt.value = val;
    opt.textContent = `${sec}s`;
    sel.appendChild(opt);
  }
  sel.value = val;
}

function applyRuntime(rt) {
  if (!rt) return;
  if (typeof rt.walk_speed === "number") speed = rt.walk_speed;
  if (typeof rt.walk_wanted === "boolean") setWalkWanted(rt.walk_wanted);
  if (typeof rt.avatar_scale === "number") {
    document.documentElement.style.setProperty("--avatar-scale", String(rt.avatar_scale));
  }
  if (rt.avatar_file) {
    loadPoseSet(rt.avatar_file).catch(() => {});
  }
  if (rt.display_name) {
    const title = document.getElementById("chatTitle");
    if (title) title.textContent = `${rt.display_name} · AI 管家`;
  }
  if (typeof rt.quote_interval_sec === "number") {
    quoteInterval = rt.quote_interval_sec * 1000;
    ensureIntervalOption(rt.quote_interval_sec);
    startQuoteTimer();
  }
  if (desktop && desktop.setAlwaysOnTop && typeof rt.always_on_top === "boolean") {
    desktop.setAlwaysOnTop(rt.always_on_top);
  }
  if (typeof rt.water_remind === "boolean") waterRemind = rt.water_remind;
  refreshHead().catch(() => {});
}

async function loadRuntime() {
  const resp = await fetch(`${API}/api/v1/maintain/runtime`);
  if (!resp.ok) return;
  applyRuntime(await resp.json());
}

document.getElementById("quitBtn").addEventListener("click", quitApp);
document.getElementById("openMaintainBtn").addEventListener("click", openMaintain);

if ("BroadcastChannel" in window) {
  const channel = new BroadcastChannel("ox-steward-runtime");
  channel.addEventListener("message", (event) => {
    if (event.data && event.data.type === "runtime") applyRuntime(event.data.payload);
    if (event.data && event.data.type === "cue") playCue(event.data.payload);
  });
}

speech.addEventListener("click", (event) => {
  event.stopPropagation();
  if (scripted) beginReturn();
});

addMsg("ox", "你好，我是桌面数字人。点我说话，右键有菜单。空白处可以点下面的软件。");
setIgnore(true);
initArea()
  .then(() => loadPoseSet(avatarFile).catch(() => {}))
  .then(() => loadRuntime().catch(() => {}))
  .then(() => refreshHead().catch(() => {}))
  .then(() => {
    startHeadPoll();
    startCuePoll();
    const demoCue = new URLSearchParams(window.location.search).get("cue");
    if (demoCue === "water") {
      playCue({ id: "demo-url", kind: "water", text: WATER_TEXT, demo: true });
    }
    loop();
  });
