function apiBase() {
  const port = new URLSearchParams(window.location.search).get("port");
  if (port) return `http://127.0.0.1:${port}`;
  if (window.location.protocol === "file:") return "http://127.0.0.1:8765";
  return "";
}

const API = apiBase();
const desktop = window.oxDesktop;
const channel = "BroadcastChannel" in window ? new BroadcastChannel("ox-steward-runtime") : null;

let status = null;
let selectedAvatar = "digital-human.png";
let selectedPose = "idle";
const POSE_OPTIONS = [
  ["idle", "站立"],
  ["walk", "行走"],
  ["sit", "坐下"],
  ["handstand", "倒立"],
  ["flip", "翻跟头"],
  ["sleep", "睡觉"],
];
let logItems = [];
let reminderItems = [];
let calView = "day";
let calCursor = new Date();

function $(id) {
  return document.getElementById(id);
}

function showPage(name) {
  const current = document.querySelector(".nav.on");
  if (current && current.dataset.page === "journal" && name !== "journal") {
    flushJournal(true);
  }
  document.querySelectorAll(".nav").forEach((btn) => {
    btn.classList.toggle("on", btn.dataset.page === name);
  });
  document.querySelectorAll(".page").forEach((el) => {
    el.classList.toggle("on", el.id === `page-${name}`);
  });
  if (name === "remind") loadReminders();
  if (name === "recurring") loadRecurring();
  if (name === "journal") loadJournal();
  if (name === "logs") loadLogs();
  if (name === "quote") loadQuote();
}

document.querySelectorAll(".nav").forEach((btn) => {
  btn.addEventListener("click", () => showPage(btn.dataset.page));
});

function paintPills() {
  $("pillBackend").textContent = `后端 ${status.backend}`;
  $("pillMock").textContent = status.ai_mock_mode ? "Mock 开" : "Mock 关";
  $("pillMock").className = `pill ${status.ai_mock_mode ? "ok" : "warn"}`;
  $("pillAdapter").textContent = status.adapter_ok ? "适配器可用" : "适配器异常";
  $("pillAdapter").className = `pill ${status.adapter_ok ? "ok" : "warn"}`;
}

function paintOverview() {
  const rt = status.runtime || {};
  $("overviewCards").innerHTML = [
    ["当前后端", status.backend],
    ["配置后端", status.backend_configured],
    ["OpenClaw Agent", status.openclaw_agent_id || "-"],
    ["场景数", String((status.scenes || []).length)],
    ["提醒数", String(status.reminders_count || 0)],
    ["形象", rt.avatar_file || "-"],
    ["姿态", POSE_OPTIONS.find((item) => item[0] === (rt.pose_action || (rt.walk_wanted ? "walk" : "idle")))?.[1] || "-"],
    ["喝水提醒", rt.water_remind ? "开" : "关"],
    ["头顶", rt.head_mode === "pin" ? "固定" : (rt.head_mode === "quote" ? "行情" : "最近")],
    ["置顶", rt.always_on_top ? "开" : "关"],
    ["行情源", status.quote_source],
    ["数据目录", status.data_dir || "-"],
  ].map(([k, v]) => `<div class="stat"><span>${k}</span><b>${v}</b></div>`).join("");
}

function poseThumb(id, avatar) {
  const base = String(avatar || "digital-human.png").replace(/\.[^.]+$/, "");
  const file = {
    idle: `${base}-front.png`,
    walk: `${base}-walk-1.png`,
    sit: `${base}-sit.png`,
    handstand: `${base}-handstand.png`,
    flip: `${base}-flip-1.png`,
    sleep: `${base}-sleep.png`,
  }[id] || avatar;
  return `./assets/${file}`;
}

function pushRuntime(data) {
  if (channel) channel.postMessage({ type: "runtime", payload: data });
  if (desktop && desktop.syncRuntime) desktop.syncRuntime(data);
}

function paintAvatarForm() {
  const rt = status.runtime || {};
  $("displayName").value = rt.display_name || "数字人";
  $("walkSpeed").value = rt.walk_speed;
  $("avatarScale").value = rt.avatar_scale;
  $("quoteInterval").value = rt.quote_interval_sec;
  $("alwaysOnTop").checked = Boolean(rt.always_on_top);
  $("waterRemind").checked = rt.water_remind !== false;
  selectedPose = rt.pose_action || (rt.walk_wanted ? "walk" : "idle");
  const avatar = rt.avatar_file || selectedAvatar || "digital-human.png";
  $("poseList").innerHTML = POSE_OPTIONS.map(([id, label]) => (
    `<button type="button" class="pose-opt ${id === selectedPose ? "on" : ""}" data-pose="${id}">
      <img src="${poseThumb(id, avatar)}" alt="${label}" />
      <span>${label}</span>
    </button>`
  )).join("");
  $("poseList").querySelectorAll("img").forEach((img) => {
    img.addEventListener("error", () => {
      img.style.display = "none";
    });
  });
  paintHeadForm();
  $("sideName").textContent = rt.display_name || "数字人";
  selectedAvatar = rt.avatar_file || (status.avatars || [])[0] || "digital-human.png";
  $("sideAvatar").src = `./assets/${selectedAvatar}`;
  $("avatarList").innerHTML = (status.avatars || []).map((name) => (
    `<button type="button" class="avatar-opt ${name === selectedAvatar ? "on" : ""}" data-file="${name}">
      <img src="./assets/${name}" alt="${name}" />
      <span>${name.replace(/\.[^.]+$/, "")}</span>
    </button>`
  )).join("");
}

document.getElementById("poseList").addEventListener("click", async (event) => {
  const btn = event.target.closest(".pose-opt");
  if (!btn) return;
  selectedPose = btn.dataset.pose;
  document.querySelectorAll(".pose-opt").forEach((el) => {
    el.classList.toggle("on", el.dataset.pose === selectedPose);
  });
  try {
    const resp = await fetch(`${API}/api/v1/maintain/runtime`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pose_action: selectedPose }),
    });
    const data = await resp.json();
    if (!resp.ok) return;
    status.runtime = { ...(status.runtime || {}), ...data };
    pushRuntime(data);
  } catch (_) {
    /* overlay 轮询会跟上 */
  }
});

document.getElementById("avatarList").addEventListener("click", (event) => {
  const btn = event.target.closest(".avatar-opt");
  if (!btn) return;
  selectedAvatar = btn.dataset.file;
  document.querySelectorAll(".avatar-opt").forEach((el) => {
    el.classList.toggle("on", el.dataset.file === selectedAvatar);
  });
  $("sideAvatar").src = `./assets/${selectedAvatar}`;
});

function paintScenes() {
  $("sceneRows").innerHTML = (status.scenes || []).map((scene) => (
    `<tr>
      <td><code>${scene.scene_id}</code></td>
      <td>${scene.name}</td>
      <td>${(scene.skill_names || []).join(", ")}</td>
      <td>${(scene.mcp_tools || []).join(", ") || "-"}</td>
      <td>${(scene.required_context || []).join(", ") || "-"}</td>
    </tr>`
  )).join("");
  $("skillList").innerHTML = (status.skills || []).map((sk) => (
    `<li><strong>${sk.name}</strong><br />${sk.summary || sk.title}</li>`
  )).join("");
  $("toolList").innerHTML = (status.tools || []).map((name) => `<li><code>${name}</code></li>`).join("");
}

function setOffline(on, text) {
  const el = $("offlineBanner");
  if (!el) return;
  el.classList.toggle("hidden", !on);
  if (text) el.textContent = text;
}

async function loadStatus() {
  const resp = await fetch(`${API}/api/v1/maintain/status`);
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  status = await resp.json();
  setOffline(false);
  paintPills();
  paintOverview();
  paintAvatarForm();
  paintScenes();
  $("quoteSource").textContent = status.quote_source;
  $("quoteSymbol").textContent = status.quote_symbol;
}

async function loadQuote() {
  const resp = await fetch(`${API}/api/v1/quotes`);
  if (!resp.ok) return;
  const q = await resp.json();
  const up = Number(q.change) > 0;
  $("qTitle").textContent = q.title || q.name;
  $("qPrice").textContent = Number(q.price).toFixed(2);
  $("qPrice").style.color = up ? "var(--up)" : "var(--accent)";
  $("qChange").textContent = `${up ? "+" : ""}${Number(q.change).toFixed(2)} (${up ? "+" : ""}${Number(q.change_pct).toFixed(2)}%)`;
  $("qStatus").textContent = q.status || "";
}

$("refreshQuote").addEventListener("click", loadQuote);

$("probeBtn").addEventListener("click", async () => {
  $("probeOut").textContent = "探测中…";
  try {
    const resp = await fetch(`${API}/api/v1/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user_message: "你好", scene_id: "steward" }),
    });
    const data = await resp.json();
    $("probeOut").textContent = JSON.stringify(
      { ok: resp.ok, backend: data.backend, scene_id: data.scene_id, reply: data.reply || data.detail },
      null,
      2,
    );
  } catch (err) {
    $("probeOut").textContent = `探测失败: ${err.message}`;
  }
});

$("avatarForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("avatarMsg").textContent = "保存中…";
  $("avatarMsg").className = "msg";
  try {
    const resp = await fetch(`${API}/api/v1/maintain/runtime`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        display_name: $("displayName").value.trim() || "数字人",
        avatar_file: selectedAvatar,
        pose_action: selectedPose,
        walk_speed: Number($("walkSpeed").value),
        avatar_scale: Number($("avatarScale").value),
        always_on_top: $("alwaysOnTop").checked,
        quote_interval_sec: Number($("quoteInterval").value),
        water_remind: $("waterRemind").checked,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      $("avatarMsg").textContent = data.detail || "保存失败";
      $("avatarMsg").className = "msg err";
      return;
    }
    status.runtime = data;
    paintOverview();
    paintAvatarForm();
    pushRuntime(data);
    $("avatarMsg").textContent = "已保存，桌面数字人会同步。";
    $("avatarMsg").className = "msg ok";
  } catch (err) {
    $("avatarMsg").textContent = err.message;
    $("avatarMsg").className = "msg err";
  }
});

function esc(text) {
  return String(text)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function pad2(n) {
  return String(n).padStart(2, "0");
}

function parseDue(raw) {
  if (!raw) return null;
  const d = new Date(raw);
  if (!Number.isNaN(d.getTime())) return d;
  const m = String(raw).match(/^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2})/);
  if (!m) return null;
  const fallback = new Date(`${m[1]}T${m[2]}:00`);
  return Number.isNaN(fallback.getTime()) ? null : fallback;
}

function ymd(d) {
  return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
}

function toLocalInput(d) {
  return `${ymd(d)}T${pad2(d.getHours())}:${pad2(d.getMinutes())}`;
}

function fromLocalInput(value) {
  const m = String(value).match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/);
  if (!m) return new Date(value);
  return new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]), Number(m[4]), Number(m[5]));
}

function startOfDay(d) {
  const x = new Date(d);
  x.setHours(0, 0, 0, 0);
  return x;
}

function startOfWeek(d) {
  const x = startOfDay(d);
  const weekday = x.getDay();
  x.setDate(x.getDate() + (weekday === 0 ? -6 : 1 - weekday));
  return x;
}

function sameDay(a, b) {
  return ymd(a) === ymd(b);
}

function weekdayLabel(d) {
  return ["日", "一", "二", "三", "四", "五", "六"][d.getDay()];
}

function remindersOn(date) {
  const key = ymd(date);
  return reminderItems.filter((item) => {
    const due = parseDue(item.due_at);
    return due && ymd(due) === key;
  });
}

function remindersAtHour(date, hour) {
  return remindersOn(date).filter((item) => {
    const due = parseDue(item.due_at);
    return due && due.getHours() === hour;
  });
}

function pickSlot(date) {
  calCursor = new Date(date);
  $("remindDue").value = toLocalInput(date);
  $("remindTitle").focus();
  paintCalendar();
}

function paintCalendar() {
  const board = $("calGrid");
  const title = $("calTitle");
  if (!board || !title) return;
  document.querySelectorAll(".cal-mode").forEach((btn) => {
    btn.classList.toggle("on", btn.dataset.calView === calView);
  });
  const today = new Date();
  if (calView === "month") {
    title.textContent = `${calCursor.getFullYear()}年${calCursor.getMonth() + 1}月`;
    board.innerHTML = renderMonth(today);
  } else if (calView === "week") {
    const start = startOfWeek(calCursor);
    const end = new Date(start);
    end.setDate(start.getDate() + 6);
    title.textContent = `${start.getMonth() + 1}月${start.getDate()}日 – ${end.getMonth() + 1}月${end.getDate()}日`;
    board.innerHTML = renderWeek(start, today);
  } else {
    title.textContent = `${calCursor.getFullYear()}年${calCursor.getMonth() + 1}月${calCursor.getDate()}日 周${weekdayLabel(calCursor)}`;
    board.innerHTML = renderDay(calCursor, today);
  }
}

function renderMonth(today) {
  const first = new Date(calCursor.getFullYear(), calCursor.getMonth(), 1);
  const gridStart = startOfWeek(first);
  const cells = [];
  for (let i = 0; i < 42; i += 1) {
    const day = new Date(gridStart);
    day.setDate(gridStart.getDate() + i);
    const items = remindersOn(day);
    const chips = items.slice(0, 3).map((item) => `<span class="chip">${esc(item.title)}</span>`).join("");
    const extra = items.length > 3 ? `<span class="chip">+${items.length - 3}</span>` : "";
    cells.push(
      `<button type="button" class="cal-day${day.getMonth() === calCursor.getMonth() ? "" : " out"}${sameDay(day, today) ? " today" : ""}${sameDay(day, calCursor) ? " on" : ""}" data-cal-date="${ymd(day)}">
        <span class="num">${day.getDate()}</span>${chips}${extra}
      </button>`,
    );
  }
  const heads = ["一", "二", "三", "四", "五", "六", "日"].map((name) => `<span>${name}</span>`).join("");
  return `<div class="cal-weekdays">${heads}</div><div class="cal-month">${cells.join("")}</div>`;
}

function renderWeek(start, today) {
  const days = Array.from({ length: 7 }, (_, i) => {
    const d = new Date(start);
    d.setDate(start.getDate() + i);
    return d;
  });
  const heads = [`<span class="head"></span>`].concat(
    days.map((d) => `<span class="head${sameDay(d, today) ? " today" : ""}">${d.getDate()} 周${weekdayLabel(d)}</span>`),
  ).join("");
  const hours = [];
  for (let hour = 8; hour <= 21; hour += 1) {
    const slots = days.map((d) => {
      const cell = new Date(d);
      cell.setHours(hour, 0, 0, 0);
      const items = remindersAtHour(d, hour);
      const chips = items.map((item) => `<span class="chip">${esc(item.title)}</span>`).join("");
      const now = today.getHours() === hour && sameDay(d, today);
      return `<button type="button" class="cal-slot${now ? " now" : ""}" data-cal-slot="${toLocalInput(cell)}">${chips}</button>`;
    }).join("");
    hours.push(`<span class="hour">${pad2(hour)}:00</span>${slots}`);
  }
  return `<div class="cal-week">${heads}${hours.join("")}</div>`;
}

function renderDay(date, today) {
  const rows = [];
  for (let hour = 7; hour <= 22; hour += 1) {
    const cell = new Date(date);
    cell.setHours(hour, 0, 0, 0);
    const items = remindersAtHour(date, hour);
    const chips = items.map((item) => `<span class="chip">${esc(item.title)}</span>`).join("");
    const now = today.getHours() === hour && sameDay(date, today);
    rows.push(
      `<div class="cal-hour-row">
        <span class="hour">${pad2(hour)}:00</span>
        <button type="button" class="cal-slot${now ? " now" : ""}" data-cal-slot="${toLocalInput(cell)}">${chips || ""}</button>
      </div>`,
    );
  }
  return `<div class="cal-day-list">${rows.join("")}</div>`;
}

async function loadReminders() {
  const resp = await fetch(`${API}/api/v1/reminders`);
  reminderItems = await resp.json();
  $("remindList").innerHTML = "";
  reminderItems.forEach((item) => {
    const li = document.createElement("li");
    li.innerHTML = `<span>${esc(String(item.due_at).replace("T", " ").slice(0, 16))} ${esc(item.title)}</span>`;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = "删";
    btn.addEventListener("click", async () => {
      await fetch(`${API}/api/v1/reminders/${item.id}`, { method: "DELETE" });
      loadReminders();
      loadStatus().catch(() => {});
    });
    li.appendChild(btn);
    $("remindList").appendChild(li);
  });
  paintCalendar();
}

function paintHeadForm() {
  const rt = (status && status.runtime) || {};
  if ($("headMode")) $("headMode").value = rt.head_mode || "latest";
  if ($("headPinText")) $("headPinText").value = rt.head_pin_text || "";
  if ($("headAlwaysShow")) $("headAlwaysShow").checked = rt.head_always_show !== false;
}

$("headForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("headFormMsg").textContent = "保存中…";
  $("headFormMsg").className = "msg";
  try {
    const resp = await fetch(`${API}/api/v1/maintain/runtime`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        head_mode: $("headMode").value,
        head_pin_text: $("headPinText").value.trim(),
        head_always_show: $("headAlwaysShow").checked,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      $("headFormMsg").textContent = data.detail || "保存失败";
      $("headFormMsg").className = "msg err";
      return;
    }
    status.runtime = data;
    paintOverview();
    paintHeadForm();
    pushRuntime(data);
    $("headFormMsg").textContent = "已保存，头顶会马上换内容。";
    $("headFormMsg").className = "msg ok";
  } catch (err) {
    $("headFormMsg").textContent = err.message;
    $("headFormMsg").className = "msg err";
  }
});

$("remindForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  await fetch(`${API}/api/v1/reminders`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      title: $("remindTitle").value,
      due_at: $("remindDue").value,
    }),
  });
  $("remindTitle").value = "";
  loadReminders();
  loadStatus().catch(() => {});
});

document.querySelectorAll(".cal-mode").forEach((btn) => {
  btn.addEventListener("click", () => {
    calView = btn.dataset.calView;
    paintCalendar();
  });
});

$("calPrev").addEventListener("click", () => {
  if (calView === "month") calCursor.setMonth(calCursor.getMonth() - 1);
  else calCursor.setDate(calCursor.getDate() - (calView === "week" ? 7 : 1));
  paintCalendar();
});

$("calNext").addEventListener("click", () => {
  if (calView === "month") calCursor.setMonth(calCursor.getMonth() + 1);
  else calCursor.setDate(calCursor.getDate() + (calView === "week" ? 7 : 1));
  paintCalendar();
});

$("calToday").addEventListener("click", () => {
  calCursor = new Date();
  paintCalendar();
});

$("calGrid").addEventListener("click", (event) => {
  const dayBtn = event.target.closest("[data-cal-date]");
  if (dayBtn) {
    const [year, month, day] = dayBtn.dataset.calDate.split("-").map(Number);
    const picked = new Date(year, month - 1, day, 9, 0, 0);
    calView = "day";
    pickSlot(picked);
    return;
  }
  const slotBtn = event.target.closest("[data-cal-slot]");
  if (slotBtn) {
    pickSlot(fromLocalInput(slotBtn.dataset.calSlot));
  }
});

$("demoWater").addEventListener("click", async () => {
  $("demoWaterMsg").textContent = "正在通知数字人…";
  $("demoWaterMsg").className = "msg";
  try {
    const resp = await fetch(`${API}/api/v1/cues/play`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ kind: "water", demo: true, recurring_id: "water" }),
    });
    const cue = await resp.json();
    if (!resp.ok) {
      $("demoWaterMsg").textContent = cue.detail || "演示失败";
      $("demoWaterMsg").className = "msg err";
      return;
    }
    if (channel) channel.postMessage({ type: "cue", payload: cue });
    $("demoWaterMsg").textContent = "已发出。数字人会走到屏幕中间面对你说话。";
    $("demoWaterMsg").className = "msg ok";
  } catch (err) {
    $("demoWaterMsg").textContent = err.message;
    $("demoWaterMsg").className = "msg err";
  }
});

function syncRecurringFields() {
  const every = $("recEvery").value;
  $("recWeekdayWrap").classList.toggle("hidden", every !== "week");
  $("recTimeWrap").classList.toggle("hidden", every !== "day" && every !== "week");
  $("recMinuteWrap").classList.toggle("hidden", every !== "hour");
}

$("recEvery").addEventListener("change", syncRecurringFields);

$("recFillWater").addEventListener("click", () => {
  $("recTitle").value = "半点喝水";
  $("recText").value = "主人，该喝水了～！";
  $("recEvery").value = "half_hour";
  syncRecurringFields();
});

function recurringPayload() {
  const every = $("recEvery").value;
  const time = ($("recTime").value || "09:00").split(":");
  const hour = Number(time[0] || 9);
  const minuteFromTime = Number(time[1] || 0);
  return {
    title: $("recTitle").value.trim(),
    text: $("recText").value.trim(),
    every,
    weekday: Number($("recWeekday").value),
    hour: every === "hour" ? 0 : hour,
    minute: every === "hour" ? Number($("recMinute").value || 0) : minuteFromTime,
    enabled: true,
  };
}

async function loadRecurring() {
  syncRecurringFields();
  const resp = await fetch(`${API}/api/v1/recurring`);
  const items = await resp.json();
  $("recurringList").innerHTML = "";
  items.forEach((item) => {
    const li = document.createElement("li");
    const badge = item.builtin ? "内置 · " : "";
    li.innerHTML = `<span><strong>${esc(item.title)}</strong><span class="meta">${badge}${esc(item.schedule || "")} · ${esc(item.text)}</span></span>`;
    const actions = document.createElement("div");
    actions.className = "actions";
    const demo = document.createElement("button");
    demo.type = "button";
    demo.className = "ok-btn";
    demo.textContent = "演示";
    demo.addEventListener("click", async () => {
      const respDemo = await fetch(`${API}/api/v1/cues/play`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kind: item.builtin ? "water" : "recurring", demo: true, recurring_id: item.id }),
      });
      const cue = await respDemo.json();
      if (respDemo.ok && channel) channel.postMessage({ type: "cue", payload: cue });
      $("recurringMsg").textContent = respDemo.ok ? "已发出演示。" : (cue.detail || "演示失败");
      $("recurringMsg").className = respDemo.ok ? "msg ok" : "msg err";
    });
    const toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "ok-btn";
    toggle.textContent = item.enabled ? "关闭" : "开启";
    toggle.addEventListener("click", async () => {
      await fetch(`${API}/api/v1/recurring/${item.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ enabled: !item.enabled }),
      });
      loadRecurring();
      loadStatus().catch(() => {});
    });
    actions.appendChild(demo);
    actions.appendChild(toggle);
    if (!item.builtin) {
      const del = document.createElement("button");
      del.type = "button";
      del.textContent = "删";
      del.addEventListener("click", async () => {
        await fetch(`${API}/api/v1/recurring/${item.id}`, { method: "DELETE" });
        loadRecurring();
      });
      actions.appendChild(del);
    }
    li.appendChild(actions);
    $("recurringList").appendChild(li);
  });
}

$("recurringForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("recurringMsg").textContent = "保存中…";
  $("recurringMsg").className = "msg";
  try {
    const resp = await fetch(`${API}/api/v1/recurring`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(recurringPayload()),
    });
    const data = await resp.json();
    if (!resp.ok) {
      $("recurringMsg").textContent = data.detail || "保存失败";
      $("recurringMsg").className = "msg err";
      return;
    }
    $("recTitle").value = "";
    $("recText").value = "";
    $("recurringMsg").textContent = `已添加「${data.title}」`;
    $("recurringMsg").className = "msg ok";
    loadRecurring();
  } catch (err) {
    $("recurringMsg").textContent = err.message;
    $("recurringMsg").className = "msg err";
  }
});

function renderLogs() {
  const level = $("logLevel").value;
  const rows = logItems.filter((item) => level === "ALL" || item.level === level);
  $("logBox").textContent = rows.length
    ? rows.map((item) => {
      const ts = (item.ts || "").slice(11, 19);
      const keys = ["scene_id", "backend", "conversation_id", "panel", "cue_kind"]
        .filter((key) => item[key])
        .map((key) => `${key}=${item[key]}`)
        .join(" ");
      return `${ts} ${item.level || "INFO"} ${item.msg || ""}${keys ? " " + keys : ""}`;
    }).join("\n")
    : "暂无日志";
}

async function loadLogs() {
  const resp = await fetch(`${API}/api/v1/maintain/logs?limit=120`);
  const data = await resp.json();
  logItems = data.items || [];
  renderLogs();
}

$("logLevel").addEventListener("change", renderLogs);
$("refreshLogs").addEventListener("click", loadLogs);

let journalDate = "";
let journalSaved = "";
let journalTimer = null;
let journalSaving = false;

function todayIso() {
  return ymd(new Date());
}

function shiftIso(iso, days) {
  const [y, m, d] = iso.split("-").map(Number);
  const dt = new Date(y, m - 1, d);
  dt.setDate(dt.getDate() + days);
  return ymd(dt);
}

function setJournalStatus(text, ok) {
  const el = $("journalStatus");
  if (!el) return;
  el.textContent = text || "";
  el.className = ok === false ? "err" : (ok ? "ok" : "");
}

function paintJournal(note) {
  journalDate = note.date;
  journalSaved = note.content || "";
  $("journalTitle").textContent = `记事 · ${note.date}`;
  $("journalPath").textContent = note.storage_label || note.storage;
  $("journalPath").title = note.path || "";
  const editor = $("journalEditor");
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
  const editor = $("journalEditor");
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
  const editor = $("journalEditor");
  editor.focus();
  const start = editor.selectionStart;
  const value = editor.value;
  const prefix = asBlock && value.trim() ? "\n\n" : (value && !value.endsWith("\n") ? "\n" : "");
  editor.value = `${value.slice(0, start)}${prefix}${text}${value.slice(start)}`;
  editor.selectionStart = editor.selectionEnd = start + prefix.length + text.length;
  scheduleJournalSave();
}

$("journalEditor").addEventListener("input", scheduleJournalSave);
$("journalPrev").addEventListener("click", async () => {
  await flushJournal(true);
  loadJournal(shiftIso(journalDate || todayIso(), -1));
});
$("journalNext").addEventListener("click", async () => {
  await flushJournal(true);
  loadJournal(shiftIso(journalDate || todayIso(), 1));
});
$("journalToday").addEventListener("click", async () => {
  await flushJournal(true);
  loadJournal(todayIso());
});
document.querySelectorAll(".journal-tools button").forEach((btn) => {
  btn.addEventListener("click", () => {
    if (btn.dataset.block) insertJournalText(btn.dataset.block, true);
    else insertJournalText(btn.dataset.md || "", false);
  });
});
$("journalAppendForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = $("journalAppend");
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

loadStatus()
  .then(() => loadQuote())
  .catch((err) => {
    setOffline(true, `后端连不上（${API || "同源"}）：${err.message}。请先运行 ./scripts/start.sh`);
    $("overviewCards").innerHTML = `<div class="stat"><span>加载失败</span><b>${err.message}</b></div>`;
  });
