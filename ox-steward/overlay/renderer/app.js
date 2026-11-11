function apiBase() {
  try {
    const port = new URLSearchParams(window.location.search).get("port");
    if (port) return `http://127.0.0.1:${port}`;
  } catch (_) {
    /* ignore */
  }
  if (window.location.protocol === "file:") return "http://127.0.0.1:8765";
  return "";
}

const API = apiBase();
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
let poseAction = "idle";
let lastPoseAt = 0;
const POSE_ACTIONS = ["idle", "walk", "sit", "handstand", "flip", "sleep"];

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

function facingUser(mode) {
  return mode === "front" || mode === "idle";
}

function poseSrcFor(mode) {
  if (!poseSet) return `./assets/${avatarFile}`;
  if (mode === "sit") return poseSet.sit || poseSet.front;
  if (mode === "handstand") return poseSet.handstand || poseSet.front;
  if (mode === "sleep") return poseSet.sleep || poseSet.front;
  if (mode === "flip") {
    const frames = poseSet.flip && poseSet.flip.length ? poseSet.flip : poseSet.walk;
    return frames[poseIndex % frames.length];
  }
  if (facingUser(mode)) return poseSet.front;
  if (mode === "turn") return poseSet.turn;
  if (poseSet.walk && poseSet.walk.length) return poseSet.walk[poseIndex % poseSet.walk.length];
  return poseSet.front || `./assets/${avatarFile}`;
}

function setPoseMode(mode) {
  poseMode = mode;
  oxWrap.classList.toggle("posed", Boolean(poseSet));
  oxWrap.classList.toggle("front-pose", Boolean(poseSet) && facingUser(mode));
  oxWrap.classList.toggle("facing", Boolean(poseSet) && (facingUser(mode) || mode === "turn"));
  if (facingUser(mode)) oxWrap.classList.remove("left");
  if (mode === "sit" || mode === "sleep" || mode === "handstand" || mode === "flip") {
    oxWrap.classList.remove("left", "facing", "front-pose");
  }
  setPoseSrc(poseSrcFor(mode));
}

function clearActionClasses() {
  POSE_ACTIONS.forEach((name) => oxWrap.classList.remove(`act-${name}`));
}

function applyActionPose() {
  walking = poseAction === "walk" && !panelOpen && !dragging && !scripted;
  clearActionClasses();
  oxWrap.classList.add(`act-${poseAction}`);
  oxWrap.classList.toggle("idle", !walking && poseAction !== "flip");
  if (walking) {
    setPoseMode("walk");
    return;
  }
  if (POSE_ACTIONS.includes(poseAction) && poseAction !== "walk") setPoseMode(poseAction);
  else setPoseMode("idle");
}

function setPoseAction(action) {
  poseAction = POSE_ACTIONS.includes(action) ? action : "idle";
  walkWanted = poseAction === "walk";
  applyActionPose();
  syncWalkMenu();
}

function persistPose(action) {
  setPoseAction(action);
  fetch(`${API}/api/v1/maintain/runtime`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pose_action: poseAction }),
  }).catch(() => {});
}

function tickWalkPose(moveSpeed) {
  if (dragging) return;
  if (walking && poseSet && poseSet.walk && poseSet.walk.length && poseMode !== "front" && poseMode !== "turn") {
    const now = performance.now();
    const sp = Math.max(Number(moveSpeed) || speed, 0.7);
    const interval = Math.max(88, 210 / sp);
    if (now - lastPoseAt < interval) return;
    lastPoseAt = now;
    poseIndex = (poseIndex + 1) % poseSet.walk.length;
    poseMode = "walk";
    setPoseSrc(poseSet.walk[poseIndex]);
    oxWrap.classList.toggle("step", poseIndex % 2 === 0);
    return;
  }
  if (scripted) return;
  if (poseAction !== "flip") return;
  const frames = poseSet && poseSet.flip && poseSet.flip.length ? poseSet.flip : null;
  if (!frames) return;
  const now = performance.now();
  if (now - lastPoseAt < 140) return;
  lastPoseAt = now;
  poseIndex = (poseIndex + 1) % frames.length;
  poseMode = "flip";
  setPoseSrc(frames[poseIndex]);
  oxWrap.classList.toggle("step", poseIndex % 2 === 0);
}

async function loadPoseSet(file) {
  avatarFile = file || "digital-human.png";
  const base = poseBase(avatarFile);
  const walk = [1, 2, 3, 4].map((i) => `./assets/${base}-walk-${i}.png`);
  const sit = `./assets/${base}-sit.png`;
  const handstand = `./assets/${base}-handstand.png`;
  const sleep = `./assets/${base}-sleep.png`;
  const flip = [1, 2, 3].map((i) => `./assets/${base}-flip-${i}.png`);
  const [walkOk, sitOk, handOk, sleepOk, flipOk] = await Promise.all([
    probeImage(walk[0]),
    probeImage(sit),
    probeImage(handstand),
    probeImage(sleep),
    probeImage(flip[0]),
  ]);
  if (!walkOk && !sitOk && !handOk && !sleepOk && !flipOk) {
    poseSet = null;
    oxWrap.classList.remove("posed", "step", "front-pose", "facing");
    applyActionPose();
    return;
  }
  poseSet = {
    walk: walkOk ? walk : [],
    front: `./assets/${base}-front.png?v=face`,
    turn: `./assets/${base}-turn.png`,
    sit: sitOk ? sit : null,
    handstand: handOk ? handstand : null,
    sleep: sleepOk ? sleep : null,
    flip: flipOk ? flip : [],
  };
  [poseSet.front, poseSet.turn, poseSet.sit, poseSet.handstand, poseSet.sleep]
    .concat(poseSet.walk)
    .concat(poseSet.flip)
    .filter(Boolean)
    .forEach((src) => {
      const img = new Image();
      img.src = src;
    });
  oxWrap.classList.add("posed");
  applyActionPose();
}

function interacting() {
  return panelOpen || !menu.classList.contains("hidden") || dragging || Boolean(scripted);
}

function setIgnore(ignore) {
  if (desktop) desktop.setIgnoreMouse(ignore);
}

function setImeComposing(on) {
  if (desktop && desktop.setImeComposing) desktop.setImeComposing(on);
}

document.addEventListener("compositionstart", () => setImeComposing(true));
document.addEventListener("compositionend", () => setImeComposing(false));

let lastBadMoveLog = 0;

function noteBadMove(detail) {
  const now = Date.now();
  if (now - lastBadMoveLog < 2000) return;
  lastBadMoveLog = now;
  if (desktop && desktop.log) desktop.log(detail);
}

function repairPos(reason) {
  const ax = Number.isFinite(area && area.x) ? area.x : 0;
  const ay = Number.isFinite(area && area.y) ? area.y : 0;
  const aw = Number.isFinite(area && area.width) && area.width > 0 ? area.width : 1440;
  const ah = Number.isFinite(area && area.height) && area.height > 0 ? area.height : 900;
  winX = ax + Math.max(40, aw - PET_W - 80);
  winY = ay + Math.max(40, ah - PET_H - 40);
  noteBadMove(`repair pos (${reason}) -> ${Math.round(winX)},${Math.round(winY)}`);
}

function applyPos() {
  if (!Number.isFinite(winX) || !Number.isFinite(winY)) repairPos("non-finite");
  if (desktop) desktop.move(winX, winY);
  if (!oxWrap.classList.contains("facing") && poseAction === "walk") {
    oxWrap.classList.toggle("left", dir < 0);
  } else if (poseAction !== "walk") {
    oxWrap.classList.remove("left");
  }
  oxWrap.classList.toggle("idle", !walking);
  try {
    localStorage.setItem("ox-stay", JSON.stringify({ x: winX, y: winY, walkWanted, poseAction }));
  } catch (_err) {
    /* ignore */
  }
}

function syncWalkMenu() {
  document.querySelectorAll("[data-action='pose']").forEach((btn) => {
    btn.classList.toggle("on", btn.dataset.pose === poseAction);
  });
}

function setWalkWanted(on) {
  setPoseAction(on ? "walk" : "idle");
}

async function initArea() {
  if (desktop && desktop.workArea) {
    const next = await desktop.workArea();
    if (next && [next.x, next.y, next.width, next.height].every((n) => Number.isFinite(n))) {
      area = next;
    } else {
      noteBadMove(`workArea ignored ${JSON.stringify(next)}`);
    }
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
    setPoseAction(restored.poseAction || (restored.walkWanted ? "walk" : "idle"));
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
  applyActionPose();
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
  } else if (poseAction === "flip" && !dragging && !panelOpen && !scripted) {
    tickWalkPose(speed);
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
  if (!Number.isFinite(event.screenX) || !Number.isFinite(event.screenY)) {
    noteBadMove(`drag down skip screen=${event.screenX},${event.screenY}`);
    return;
  }
  if (!Number.isFinite(winX) || !Number.isFinite(winY)) repairPos("drag-down");
  if (scripted) endCue();
  dragging = true;
  walking = false;
  pet.classList.add("dragging");
  dragOff = { x: event.screenX - winX, y: event.screenY - winY };
  setIgnore(false);
});

window.addEventListener("mousemove", (event) => {
  if (!dragging) return;
  if (!Number.isFinite(event.screenX) || !Number.isFinite(event.screenY)) {
    noteBadMove(`drag move skip screen=${event.screenX},${event.screenY}`);
    return;
  }
  winX = event.screenX - dragOff.x;
  winY = event.screenY - dragOff.y;
  applyPos();
});

window.addEventListener("mouseup", () => {
  if (!dragging) return;
  dragging = false;
  pet.classList.remove("dragging");
  walking = walkWanted && !panelOpen && !scripted;
  applyActionPose();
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
  if (action === "maintain") openMaintain();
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
  flushJournal(true);
  chatPanel.classList.add("hidden");
  walking = walkWanted && !scripted;
  applyActionPose();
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
  if (name !== "journal") flushJournal(true);
  if (name === "remind") loadReminders();
  if (name === "journal") loadJournal();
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
  const thinking = document.createElement("div");
  thinking.className = "msg ox";
  thinking.textContent = "管家思考中…";
  messagesEl.appendChild(thinking);
  messagesEl.scrollTop = messagesEl.scrollHeight;
  try {
    const resp = await fetch(`${API}/api/v1/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      signal: AbortSignal.timeout(180000),
      body: JSON.stringify({
        user_message: text,
        scene_id: "auto",
        conversation_id: conversationId,
      }),
    });
    const data = await resp.json();
    thinking.remove();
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
    thinking.remove();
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
  const empty = document.getElementById("remindEmpty");
  ul.innerHTML = "";
  items.forEach((item) => {
    const li = document.createElement("li");
    li.innerHTML = `<span>${item.due_at.replace("T", " ").slice(0, 16)} ${item.title}</span>`;
    ul.appendChild(li);
  });
  if (empty) empty.classList.toggle("hidden", items.length > 0);
}

let journalDate = "";
let journalSaved = "";
let journalTimer = null;
let journalSaving = false;

function todayIso() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function shiftIso(iso, days) {
  const [y, m, d] = iso.split("-").map(Number);
  const dt = new Date(y, m - 1, d);
  dt.setDate(dt.getDate() + days);
  return `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
}

function setJournalStatus(text, ok) {
  const el = document.getElementById("journalStatus");
  el.textContent = text || "";
  el.style.color = ok === false ? "#ffb4b4" : ok ? "#2fce7a" : "";
}

function paintJournal(note) {
  journalDate = note.date;
  journalSaved = note.content || "";
  document.getElementById("journalTitle").textContent = `记事 · ${note.date}`;
  document.getElementById("journalPath").textContent = note.storage_label || note.storage;
  document.getElementById("journalPath").title = note.path || "";
  const editor = document.getElementById("journalEditor");
  if (editor.value !== journalSaved) editor.value = journalSaved;
  setJournalStatus(note.exists ? "已载入" : "新日记", true);
}

async function loadJournal(date) {
  const query = date || journalDate || todayIso();
  try {
    const resp = await fetch(`${API}/api/v1/journal?date=${encodeURIComponent(query)}`);
    if (!resp.ok) {
      setJournalStatus("读取失败", false);
      return;
    }
    paintJournal(await resp.json());
  } catch (err) {
    setJournalStatus(err.message || "读取失败", false);
  }
}

async function flushJournal(silent) {
  const editor = document.getElementById("journalEditor");
  if (!editor) return;
  const content = editor.value;
  if (content === journalSaved) return;
  if (journalSaving) return;
  journalSaving = true;
  if (!silent) setJournalStatus("保存中…");
  try {
    const resp = await fetch(`${API}/api/v1/journal`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ date: journalDate || todayIso(), content }),
    });
    if (!resp.ok) {
      setJournalStatus("保存失败", false);
      return;
    }
    paintJournal(await resp.json());
    if (!silent) setJournalStatus("已保存", true);
  } catch (err) {
    setJournalStatus(err.message || "保存失败", false);
  } finally {
    journalSaving = false;
  }
}

function scheduleJournalSave() {
  if (journalTimer) clearTimeout(journalTimer);
  journalTimer = setTimeout(() => flushJournal(false), 1500);
}

function insertJournalText(text, asBlock) {
  const editor = document.getElementById("journalEditor");
  editor.focus();
  const start = editor.selectionStart;
  const value = editor.value;
  const prefix = asBlock && value.trim() ? "\n\n" : (value && !value.endsWith("\n") ? "\n" : "");
  editor.value = `${value.slice(0, start)}${prefix}${text}${value.slice(start)}`;
  editor.selectionStart = editor.selectionEnd = start + prefix.length + text.length;
  scheduleJournalSave();
}

document.getElementById("journalEditor").addEventListener("input", scheduleJournalSave);
document.getElementById("journalPrev").addEventListener("click", async () => {
  await flushJournal(true);
  loadJournal(shiftIso(journalDate || todayIso(), -1));
});
document.getElementById("journalNext").addEventListener("click", async () => {
  await flushJournal(true);
  loadJournal(shiftIso(journalDate || todayIso(), 1));
});
document.getElementById("journalToday").addEventListener("click", async () => {
  await flushJournal(true);
  loadJournal(todayIso());
});
document.querySelectorAll(".journal-tools button").forEach((btn) => {
  btn.addEventListener("click", () => {
    if (btn.dataset.block) insertJournalText(btn.dataset.block, true);
    else insertJournalText(btn.dataset.md || "", false);
  });
});
document.getElementById("journalAppendForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = document.getElementById("journalAppend");
  const text = input.value.trim();
  if (!text) return;
  await flushJournal(true);
  try {
    const resp = await fetch(`${API}/api/v1/journal/append`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ date: journalDate || todayIso(), text }),
    });
    if (!resp.ok) {
      setJournalStatus("写入失败", false);
      return;
    }
    input.value = "";
    paintJournal(await resp.json());
    setJournalStatus("已写入", true);
  } catch (err) {
    setJournalStatus(err.message || "写入失败", false);
  }
});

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
  if (typeof rt.walk_speed === "number" && Number.isFinite(rt.walk_speed)) speed = rt.walk_speed;
  const nextPose = rt.pose_action || (typeof rt.walk_wanted === "boolean" ? (rt.walk_wanted ? "walk" : poseAction) : poseAction);
  const poseChanged = nextPose !== poseAction;
  if (rt.pose_action) poseAction = rt.pose_action;
  else if (typeof rt.walk_wanted === "boolean") poseAction = rt.walk_wanted ? "walk" : "idle";
  walkWanted = poseAction === "walk";
  if (typeof rt.avatar_scale === "number") {
    document.documentElement.style.setProperty("--avatar-scale", String(rt.avatar_scale));
  }
  const avatarChanged = Boolean(rt.avatar_file) && rt.avatar_file !== avatarFile;
  if (avatarChanged) {
    loadPoseSet(rt.avatar_file).catch(() => applyActionPose());
  } else if (poseChanged) {
    applyActionPose();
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

const quitBtn = document.getElementById("quitBtn");
if (quitBtn) quitBtn.addEventListener("click", quitApp);

if ("BroadcastChannel" in window) {
  const channel = new BroadcastChannel("ox-steward-runtime");
  channel.addEventListener("message", (event) => {
    if (event.data && event.data.type === "runtime") applyRuntime(event.data.payload);
    if (event.data && event.data.type === "cue") playCue(event.data.payload);
  });
}

if (desktop && desktop.onRuntime) {
  desktop.onRuntime((payload) => applyRuntime(payload));
}

setInterval(() => {
  loadRuntime().catch(() => {});
}, 2000);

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
