function apiBase() {
  const port = new URLSearchParams(window.location.search).get("port");
  if (port) return `http://127.0.0.1:${port}`;
  if (window.location.protocol === "file:") return "http://127.0.0.1:8765";
  return "";
}

const API = apiBase();
const channel = "BroadcastChannel" in window ? new BroadcastChannel("ox-steward-runtime") : null;

let status = null;
let selectedAvatar = "digital-human.png";
let logItems = [];

function $(id) {
  return document.getElementById(id);
}

function showPage(name) {
  document.querySelectorAll(".nav").forEach((btn) => {
    btn.classList.toggle("on", btn.dataset.page === name);
  });
  document.querySelectorAll(".page").forEach((el) => {
    el.classList.toggle("on", el.id === `page-${name}`);
  });
  if (name === "remind") loadReminders();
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
    ["场景数", String((status.scenes || []).length)],
    ["提醒数", String(status.reminders_count || 0)],
    ["形象", rt.avatar_file || "-"],
    ["走动", rt.walk_wanted ? "开" : "关"],
    ["喝水提醒", rt.water_remind ? "开" : "关"],
    ["头顶", rt.head_mode === "pin" ? "固定" : (rt.head_mode === "quote" ? "行情" : "最近")],
    ["置顶", rt.always_on_top ? "开" : "关"],
    ["行情源", status.quote_source],
  ].map(([k, v]) => `<div class="stat"><span>${k}</span><b>${v}</b></div>`).join("");
}

function paintAvatarForm() {
  const rt = status.runtime || {};
  $("displayName").value = rt.display_name || "数字人";
  $("walkSpeed").value = rt.walk_speed;
  $("avatarScale").value = rt.avatar_scale;
  $("quoteInterval").value = rt.quote_interval_sec;
  $("walkWanted").checked = Boolean(rt.walk_wanted);
  $("alwaysOnTop").checked = Boolean(rt.always_on_top);
  $("waterRemind").checked = rt.water_remind !== false;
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
        walk_wanted: $("walkWanted").checked,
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
    if (channel) channel.postMessage({ type: "runtime", payload: data });
    $("avatarMsg").textContent = "已保存，桌面数字人会同步。";
    $("avatarMsg").className = "msg ok";
  } catch (err) {
    $("avatarMsg").textContent = err.message;
    $("avatarMsg").className = "msg err";
  }
});

async function loadReminders() {
  const resp = await fetch(`${API}/api/v1/reminders`);
  const items = await resp.json();
  $("remindList").innerHTML = "";
  items.forEach((item) => {
    const li = document.createElement("li");
    li.innerHTML = `<span>${String(item.due_at).replace("T", " ").slice(0, 16)} ${item.title}</span>`;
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
    if (channel) channel.postMessage({ type: "runtime", payload: data });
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

$("demoWater").addEventListener("click", async () => {
  $("demoWaterMsg").textContent = "正在通知数字人…";
  $("demoWaterMsg").className = "msg";
  try {
    const resp = await fetch(`${API}/api/v1/cues/play`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ kind: "water", demo: true }),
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

loadStatus()
  .then(() => loadQuote())
  .catch((err) => {
    setOffline(true, `后端连不上（${API || "同源"}）：${err.message}。请先运行 ./scripts/start.sh`);
    $("overviewCards").innerHTML = `<div class="stat"><span>加载失败</span><b>${err.message}</b></div>`;
  });
