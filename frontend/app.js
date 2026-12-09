"use strict";

// ---- Backend bağlantısı ----
const BACKEND_URL = "http://127.0.0.1:8000";

async function httpGet(path) {
  const resp = await fetch(`${BACKEND_URL}${path}`);
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return resp.json();
}

async function httpPost(path, body) {
  const resp = await fetch(`${BACKEND_URL}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return resp.json();
}

async function httpDelete(path) {
  const resp = await fetch(`${BACKEND_URL}${path}`, { method: "DELETE" });
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return resp.json();
}

async function tauriInvoke(cmd, args) {
  if (window.__TAURI__ && window.__TAURI__.invoke) {
    return window.__TAURI__.invoke(cmd, args);
  }
  if (cmd === "list_agents") return httpGet("/agents");
  if (cmd === "send_message") {
    return httpPost("/chat", args);
  }
  throw new Error(`Bilinmeyen komut: ${cmd}`);
}

// ---- DOM ----
const messagesEl = document.getElementById("messages");
const messageInput = document.getElementById("messageInput");
const chatForm = document.getElementById("chatForm");
const agentListEl = document.getElementById("agentList");
const selectedAgentEl = document.getElementById("selectedAgent");
const sessionBadgeEl = document.getElementById("sessionBadge");
const statusEl = document.getElementById("status");
const btnTheme = document.getElementById("btnTheme");
const btnNewSession = document.getElementById("btnNewSession");
const sessionSearch = document.getElementById("sessionSearch");
const sessionListEl = document.getElementById("sessionList");
const btnExportSession = document.getElementById("btnExportSession");
const btnDeleteSession = document.getElementById("btnDeleteSession");
const slashHint = document.getElementById("slashHint");
const editDialog = document.getElementById("editDialog");
const editForm = document.getElementById("editForm");
const btnEditCancel = document.getElementById("btnEditCancel");

// Browser panel
const btnBrowserLaunch = document.getElementById("btnBrowserLaunch");
const btnBrowserGoto = document.getElementById("browserGoto");
const btnBrowserCloseAll = document.getElementById("btnBrowserCloseAll");
const btnBrowserClick = document.getElementById("btnBrowserClick");
const btnBrowserType = document.getElementById("btnBrowserType");
const btnBrowserScreenshot = document.getElementById("btnBrowserScreenshot");
const browserTypeEl = document.getElementById("browserType");
const browserUrlEl = document.getElementById("browserUrl");
const browserSelectorEl = document.getElementById("browserSelector");
const browserTextEl = document.getElementById("browserText");
const browserResultEl = document.getElementById("browserResult");

// Virtual Computer panel
const btnVcCreate = document.getElementById("btnVcCreate");
const btnVcList = document.getElementById("btnVcList");
const btnVcStart = document.getElementById("btnVcStart");
const btnVcStop = document.getElementById("btnVcStop");
const btnVcDelete = document.getElementById("btnVcDelete");
const btnVcScreen = document.getElementById("btnVcScreen");
const btnVcContent = document.getElementById("btnVcContent");
const btnVcGoto = document.getElementById("btnVcGoto");
const btnVcClick = document.getElementById("btnVcClick");
const btnVcType = document.getElementById("btnVcType");
const vcNameEl = document.getElementById("vcName");
const vcBrowserTypeEl = document.getElementById("vcBrowserType");
const vcIdEl = document.getElementById("vcId");
const vcInputEl = document.getElementById("vcInput");
const vcResultEl = document.getElementById("vcResult");

// State
let currentAgent = "supervisor";
let agents = [];
let currentSessionId = null;
let sessions = [];
let editingIndex = null;
let editSessionId = null;
let draftTimer = null;
let theme = localStorage.getItem("grok_theme") || "dark";

// ---- Yardımcılar ----
function escapeHtml(text) {
  const d = document.createElement("div");
  d.textContent = text;
  return d.innerHTML;
}

function setStatus(text) {
  if (statusEl) statusEl.textContent = text;
}

function showBrowserResult(html) {
  browserResultEl.style.display = "block";
  browserResultEl.innerHTML = html;
}

function showVcResult(html) {
  vcResultEl.style.display = "block";
  vcResultEl.innerHTML = html;
}

// ---- Tema ----
function applyTheme(t) {
  theme = t;
  document.documentElement.setAttribute("data-theme", t);
  localStorage.setItem("grok_theme", t);
  btnTheme.textContent = t === "dark" ? "☀️" : "🌙";
}

btnTheme.addEventListener("click", () => applyTheme(theme === "dark" ? "light" : "dark"));

// ---- Basit markdown dönüştürücü ----
function renderMarkdown(text) {
  let html = escapeHtml(text);
  // Kalın **text**
  html = html.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  // İtalik *text*
  html = html.replace(/\*(.+?)\*/g, "<em>$1</emphasis>");
  // Kod `text`
  html = html.replace(/`([^`]+)`/g, "<code>$1</code>");
  // Linkler [text](url)
  html = html.replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
  // Başlıklar
  html = html.replace(/^### (.*$)/gim, "<h3>$1</h3>");
  html = html.replace(/^## (.*$)/gim, "<h2>$1</h2>");
  html = html.replace(/^# (.*$)/gim, "<h1>$1</h1>");
  // Kod blokları ```lang\n...\n```
  html = html.replace(/```(\w+)\n([\s\S]*?)\n```/g, '<pre><code class="language-$1">$2</code></pre>');
  html = html.replace(/```\n([\s\S]*?)\n```/g, '<pre><code>$1</code></pre>');
  // Satır sonları
  html = html.replace(/\n/g, "<br>");
  return html;
}

// ---- Mesaj render ----
function formatTime(iso) {
  if (!iso) return "";
  try {
    return new Date(iso).toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
  } catch (e) {
    return iso;
  }
}

function addMessage(msg, index) {
  const role = msg.role;
  const isUser = role === "user";
  const wrapper = document.createElement("div");
  wrapper.className = `message ${role} msg-${index}`;
  wrapper.dataset.index = index;

  let html = renderMarkdown(msg.content || "");
  if (msg.edited) html = `<span class="edit-badge">[düzenlendi]</span> ${html}`;

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.innerHTML = html;
  wrapper.appendChild(bubble);

  // Meta: kim + zaman + işlemler
  const meta = document.createElement("div");
  meta.className = "meta";
  const who = isUser ? "Siz" : `Ajan: ${msg.agent || currentAgent}`;
  meta.innerHTML = `${who} <span class="msg-time">${formatTime(msg.timestamp)}</span>`;

  // İşlem butonları (kullanıcı mesajı için düzenle/sil, herkes için tepki/sabitle)
  const actions = document.createElement("div");
  actions.className = "msg-actions";
  if (isUser) {
    actions.innerHTML = `
      <button class="msg-btn edit" title="Düzenle" onclick="app.editMessage(${index})">✏️</button>
      <button class="msg-btn delete" title="Sil" onclick="app.deleteMessage(${index})">🗑️</button>
    `;
  }
  actions.innerHTML += `
    <button class="msg-btn react" title="Tepki" onclick="app.toggleReaction(${index}, '👍')">👍</button>
    <button class="msg-btn react" title="Tepki" onclick="app.toggleReaction(${index}, '❤️')">❤️</button>
    <button class="msg-btn pin" title="${msg.pinned ? 'Sabitleyi kaldır' : 'Sabitle'}" onclick="app.togglePin(${index})">${msg.pinned ? '📌' : '📍'}</button>
  `;

  // Tepkiler
  if (msg.reactions && msg.reactions.length) {
    const rx = document.createElement("div");
    rx.className = "reactions";
    rx.textContent = msg.reactions.join(" ");
    wrapper.appendChild(rx);
  }

  wrapper.appendChild(meta);
  wrapper.appendChild(actions);
  messagesEl.appendChild(wrapper);
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

function renderMessages(messages) {
  messagesEl.innerHTML = "";
  if (!messages || messages.length === 0) {
    const empty = document.createElement("div");
    empty.className = "empty";
    empty.textContent = "Henüz mesaj yok. Bir mesaj yazarak başlayın.";
    messagesEl.appendChild(empty);
    return;
  }
  messages.forEach((m, i) => addMessage(m, i));
}

// ---- Ajanlar ----
async function loadAgents() {
  try {
    agents = await tauriInvoke("list_agents", {});
    renderAgentList();
    setStatus("Bağlantı hazır");
  } catch (err) {
    console.error(err);
    setStatus("Bağlantı hatası: " + err.message);
    agents = [
      { name: "supervisor", agent_type: "SupervisorAgent" },
      { name: "code", agent_type: "CodeAgent" },
      { name: "research", agent_type: "ResearchAgent" },
      { name: "writer", agent_type: "WriterAgent" },
      { name: "analyst", agent_type: "AnalystAgent" },
    ];
    renderAgentList();
  }
}

function renderAgentList() {
  agentListEl.innerHTML = "";
  agents.forEach((a) => {
    const item = document.createElement("div");
    item.className = "agent-item";
    item.textContent = `${a.name} (${a.agent_type})`;
    item.onclick = () => {
      currentAgent = a.name;
      selectedAgentEl.textContent = a.name;
      [...agentListEl.children].forEach((c) => (c.style.background = ""));
      item.style.background = "#8b5cf6";
      item.style.color = "white";
    };
    agentListEl.appendChild(item);
  });
}

// ---- Oturumlar ----
async function loadSessions() {
  try {
    sessions = await httpGet("/chat/sessions");
    renderSessionList();
  } catch (err) {
    console.error(err);
    sessions = [];
    renderSessionList();
  }
}

function renderSessionList() {
  sessionListEl.innerHTML = "";
  const filter = (sessionSearch.value || "").toLowerCase();
  const filtered = sessions.filter(
    (s) =>
      (s.title || "").toLowerCase().includes(filter) ||
      (s.agent_name || "").toLowerCase().includes(filter)
  );
  if (filtered.length === 0) {
    const empty = document.createElement("div");
    empty.className = "empty";
    empty.textContent = "Sohbet bulunamadı.";
    sessionListEl.appendChild(empty);
    return;
  }
  filtered.forEach((s) => {
    const item = document.createElement("div");
    item.className = `session-item${currentSessionId === s.id ? " active" : ""}${s.favorite ? " favorite" : ""}${s.archived ? " archived" : ""}`;
    item.innerHTML = `
      <div class="session-title">${escapeHtml(s.title || "Yeni sohbet")}${s.favorite ? " ⭐" : ""}${s.archived ? " 🗄️" : ""}</div>
      <div class="session-meta">${escapeHtml(s.agent_name || "supervisor")} • ${s.message_count} mesaj</div>
    `;
    item.onclick = () => loadSession(s.id);
    sessionListEl.appendChild(item);
  });
}

async function newSession() {
  currentSessionId = null;
  sessionBadgeEl.textContent = "Yeni oturum";
  selectedAgentEl.textContent = currentAgent;
  renderMessages([]);
  renderSessionList();
  updateSessionActions();
  messageInput.value = "";
  messageInput.focus();
  setStatus("Yeni sohbet başlatıldı");
}

async function loadSession(sessionId) {
  currentSessionId = sessionId;
  setStatus("Sohbet yükleniyor...");
  try {
    const messages = await httpGet(`/chat/history/${sessionId}`);
    renderMessages(messages);
    const session = sessions.find((s) => s.id === sessionId);
    if (session) {
      selectedAgentEl.textContent = session.agent_name || currentAgent;
      currentAgent = session.agent_name || currentAgent;
      sessionBadgeEl.textContent = session.title || "Yeni sohbet";
    }
    renderSessionList();
    updateSessionActions();
    setStatus("Hazır");
    messageInput.focus();
  } catch (err) {
    console.error(err);
    setStatus("Sohbet yüklenemedi: " + err.message);
  }
}

async function deleteCurrentSession() {
  if (!currentSessionId) return;
  if (!confirm("Bu sohbeti silmek istediğinize emin misiniz?")) return;
  try {
    await httpDelete(`/chat/session/${currentSessionId}`);
    currentSessionId = null;
    await loadSessions();
    renderMessages([]);
    updateSessionActions();
    setStatus("Sohbet silindi");
    messageInput.focus();
  } catch (err) {
    setStatus("Silme başarısız: " + err.message);
  }
}

async function exportCurrentSession() {
  if (!currentSessionId) return;
  try {
    const resp = await fetch(`${BACKEND_URL}/chat/export/${currentSessionId}`);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    const cd = resp.headers.get("content-disposition") || "";
    const m = cd.match(/filename="(.+)"/);
    a.download = m ? m[1] : "sohbet.json";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    setStatus("Sohbet dışa aktarıldı");
  } catch (err) {
    setStatus("Dışa aktarma başarısız: " + err.message);
  }
}

function updateSessionActions() {
  const has = !!currentSessionId;
  btnExportSession.disabled = !has;
  btnDeleteSession.disabled = !has;
}

sessionSearch.addEventListener("input", renderSessionList);
btnNewSession.addEventListener("click", newSession);
btnExportSession.addEventListener("click", exportCurrentSession);
btnDeleteSession.addEventListener("click", deleteCurrentSession);

// ---- Mesaj gönder ----
async function sendMessage(e) {
  e.preventDefault();
  const text = messageInput.value.trim();
  if (!text) return;

  // Slash komutları
  if (text.startsWith("/")) {
    await handleSlash(text);
    messageInput.value = "";
    return;
  }

  addMessage({ role: "user", content: text, timestamp: new Date().toISOString() }, -1);
  messageInput.value = "";
  localStorage.removeItem(`grok_draft_${currentSessionId}`);
  setStatus("Ajan yanıtlıyor...");

  try {
    const result = await tauriInvoke("send_message", {
      message: text,
      agent_name: currentAgent,
      session_id: currentSessionId || undefined,
    });
    currentSessionId = result.session_id || currentSessionId;
    sessionBadgeEl.textContent = result.session_id ? result.session_id.slice(0, 8) + "…" : "Yeni oturum";
    addMessage({ role: "assistant", content: result.reply, agent: result.agent_used, timestamp: new Date().toISOString() }, -1);
    setStatus("Hazır");
    await loadSessions();
    renderSessionList();
    updateSessionActions();
    messageInput.focus();
  } catch (err) {
    console.error(err);
    addMessage({ role: "assistant", content: "Hata: " + err.message, agent: "system", timestamp: new Date().toISOString() }, -1);
    setStatus("Hata oluştu");
  }
}

chatForm.onsubmit = sendMessage;
messageInput.onkeypress = (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendMessage(e);
  }
};

// Otomatik taslak
messageInput.addEventListener("input", () => {
  if (currentSessionId) {
    localStorage.setItem(`grok_draft_${currentSessionId}`, messageInput.value);
  }
  const t = messageInput.value;
  slashHint.style.display = t.startsWith("/") ? "block" : "none";
  slashHint.textContent = t.startsWith("/") ? "Slash komutu: /help, /clear, /new, /agent, /tools" : "";
});

// ---- Slash komutları ----
async function handleSlash(text) {
  const parts = text.slice(1).trim().split(/\s+/);
  const cmd = parts[0].toLowerCase();
  const args = parts.slice(1);
  if (cmd === "help") {
    addMessage({ role: "assistant", content: "/help — yardım\n/clear — sohbeti temizle\n/new — yeni oturum\n/agent <isim> — ajanı değiştir\n/tools — araçları listele", agent: "system", timestamp: new Date().toISOString() }, -1);
  } else if (cmd === "clear") {
    renderMessages([]);
    setStatus("Sohbet temizlendi");
  } else if (cmd === "new") {
    await newSession();
  } else if (cmd === "agent") {
    if (!args.length) {
      setStatus(`Ajan: ${currentAgent}`);
    } else {
      currentAgent = args[0];
      selectedAgentEl.textContent = currentAgent;
      setStatus(`Ajan değiştirildi: ${currentAgent}`);
    }
  } else if (cmd === "tools") {
    addMessage({ role: "assistant", content: "Araçlar: web_search, browser, filesystem, shell, desktop (via /browser endpoints)", agent: "system", timestamp: new Date().toISOString() }, -1);
  } else {
    addMessage({ role: "assistant", content: `Bilinmeyen komut: /${cmd}. /help için yardım.`, agent: "system", timestamp: new Date().toISOString() }, -1);
  }
}

// ---- Mesaj işlemleri (düzenle/sil/tepki/sabitle) ----
window.app = {
  editMessage(index) {
    if (!currentSessionId) return;
    editingIndex = index;
    editSessionId = currentSessionId;
    const msg = messagesEl.children[index];
    const content = msg.querySelector(".bubble") ? msg.querySelector(".bubble").innerText : "";
    editForm.querySelector("[name=content]").value = content;
    editForm.querySelector("[name=index]").value = index;
    editDialog.showModal();
  },
  async toggleReaction(index, reaction) {
    if (!currentSessionId) return;
    try {
      await httpPost(`/chat/reactions/${currentSessionId}/${index}`, { reaction });
      const messages = await httpGet(`/chat/history/${currentSessionId}`);
      renderMessages(messages);
    } catch (e) {
      setStatus("Tepki eklenemedi: " + e.message);
    }
  },
  async togglePin(index) {
    if (!currentSessionId) return;
    try {
      await httpPost(`/chat/pinned/${currentSessionId}/${index}`, {});
      const messages = await httpGet(`/chat/history/${currentSessionId}`);
      renderMessages(messages);
    } catch (e) {
      setStatus("Sabitleme başarısız: " + e.message);
    }
  },
  async deleteMessage(index) {
    if (!currentSessionId || !confirm("Mesajı silmek istediğinize emin misiniz?")) return;
    try {
      await httpDelete(`/chat/message/${currentSessionId}/${index}`);
      const messages = await httpGet(`/chat/history/${currentSessionId}`);
      renderMessages(messages);
    } catch (e) {
      setStatus("Silme başarısız: " + e.message);
    }
  },
};

editForm.onsubmit = async (e) => {
  e.preventDefault();
  if (editSessionId === null || editingIndex === null) return;
  const content = editForm.querySelector("[name=content]").value.trim();
  if (!content) return;
  try {
    await httpPost(`/chat/message/${editSessionId}/${editingIndex}`, { content });
    editDialog.close();
    const messages = await httpGet(`/chat/history/${editSessionId}`);
    renderMessages(messages);
    setStatus("Mesaj güncellendi");
  } catch (err) {
    setStatus("Güncelleme başarısız: " + err.message);
  }
};
btnEditCancel.onclick = () => editDialog.close();

// ---- Özelajan modal ----
const newAgentDialog = document.getElementById("newAgentDialog");
const newAgentForm = document.getElementById("newAgentForm");
const btnNewAgent = document.getElementById("btnNewAgent");
const btnCancel = document.getElementById("btnCancel");
btnNewAgent.onclick = () => newAgentDialog.showModal();
btnCancel.onclick = () => newAgentDialog.close();
newAgentForm.onsubmit = async (e) => {
  e.preventDefault();
  const fd = new FormData(newAgentForm);
  const payload = {
    name: fd.get("name"),
    role: fd.get("role"),
    purpose: fd.get("purpose"),
    system_prompt: fd.get("system_prompt"),
    provider: fd.get("provider"),
    model: fd.get("model") || "default",
    api_key: fd.get("api_key") || "",
  };
  try {
    const resp = await fetch(`${BACKEND_URL}/agents/custom`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!resp.ok) {
      const err = await resp.json();
      throw new Error(err.detail || "Oluşturma başarısız");
    }
    newAgentDialog.close();
    newAgentForm.reset();
    await loadAgents();
    setStatus("Yeni ajan oluşturuldu");
  } catch (err) {
    alert("Hata: " + err.message);
  }
};

// ---- Browser (sanal PC) panel ----
async function browserCall(method, path, body) {
  try {
    const opts = { method, headers: { "Content-Type": "application/json" } };
    if (body) opts.body = JSON.stringify(body);
    const resp = await fetch(`${BACKEND_URL}${path}`, opts);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    return await resp.json();
  } catch (err) {
    showBrowserResult(`<div class="error">Hata: ${err.message}</div>`);
    throw err;
  }
}

btnBrowserLaunch.onclick = async () => {
  try {
    const r = await browserCall("POST", "/browser/launch", {
      browser_type: browserTypeEl.value,
      headless: true,
    });
    showBrowserResult(`<div class="ok">Oturum açıldı: ${r.session_id} (${r.browser_type})</div>`);
  } catch (e) {}
};
btnBrowserGoto.onclick = async () => {
  try {
    const r = await browserCall("POST", "/browser/goto", {
      session_id: browserUrlEl.dataset.sessionId || "",
      url: browserUrlEl.value,
    });
    browserUrlEl.dataset.sessionId = r.session_id || browserUrlEl.dataset.sessionId;
    showBrowserResult(`<div class="ok">Gitildi: ${r.url}<br>Başlık: ${r.title}</div>`);
  } catch (e) {}
};
btnBrowserCloseAll.onclick = async () => {
  try {
    const r = await browserCall("POST", "/browser/close_all", {});
    showBrowserResult(`<div class="ok">Kapatılan: ${r.closed}</div>`);
    browserUrlEl.dataset.sessionId = "";
  } catch (e) {}
};
btnBrowserClick.onclick = async () => {
  try {
    const r = await browserCall("POST", "/browser/click", {
      session_id: browserUrlEl.dataset.sessionId || "",
      selector: browserSelectorEl.value,
    });
    showBrowserResult(`<div class="ok">Tıklandı: ${r.selector}</div>`);
  } catch (e) {}
};
btnBrowserType.onclick = async () => {
  try {
    const r = await browserCall("POST", "/browser/type", {
      session_id: browserUrlEl.dataset.sessionId || "",
      selector: browserSelectorEl.value,
      text: browserTextEl.value,
    });
    showBrowserResult(`<div class="ok">Yazıldı: ${r.value}</div>`);
  } catch (e) {}
};
btnBrowserScreenshot.onclick = async () => {
  try {
    const r = await browserCall("POST", "/browser/screenshot", {
      session_id: browserUrlEl.dataset.sessionId || "",
      full_page: false,
    });
    showBrowserResult(`<div class="ok">Ekran görüntüsü alındı (${Math.round(r.screenshot_base64.length / 1024)} KB)</div><img src="data:image/png;base64,${r.screenshot_base64}" style="max-width:100%;border:1px solid var(--border);border-radius:6px;margin-top:6px;" />`);
  } catch (e) {}
};

// ---- Başlat ----
Promise.all([loadAgents(), loadSessions()]).then(() => {
  applyTheme(theme);
  newSession();
});

// Draft geri yükle
window.addEventListener("load", () => {
  if (currentSessionId) {
    const saved = localStorage.getItem(`grok_draft_${currentSessionId}`);
    if (saved) messageInput.value = saved;
  }
});

// Sağlık kontrolü (periyodik)
setInterval(async () => {
  try {
    const h = await httpGet("/health");
    if (h.status === "ok") setStatus(`Hazır • ${h.agents} ajan • ${h.browser_sessions} tarayıcı • ${h.chat_sessions} sohbet`);
  } catch (e) {
    // ignore
  }
}, 15000);

// ---- Yeni browser otomasyonu handlerları ----
btnBrowserWaitSelector.onclick = async () => {
  try {
    const r = await browserCall("POST", "/browser/wait_for_selector", {
      session_id: browserUrlEl.dataset.sessionId || "",
      selector: browserSelectorEl.value,
    });
    showBrowserResult(`<div class="ok">Bekleme tamam: ${r.selector}</div>`);
  } catch (e) {}
};
btnBrowserLinks.onclick = async () => {
  try {
    const sid = browserUrlEl.dataset.sessionId || "";
    const r = await browserCall("GET", `/browser/get_links/${sid}`, null);
    showBrowserResult(
      `<div class="ok">${r.count} link bulundu</div>${(r.links || [])
        .map(
          (l) =>
            `<div style="font-size:0.8rem;margin:2px 0;"><a href="${escapeHtml(l.href)}" target="_blank">${escapeHtml(l.text || l.href)}</a></div>`
        )
        .join("")}`
    );
  } catch (e) {}
};
btnBrowserImages.onclick = async () => {
  try {
    const sid = browserUrlEl.dataset.sessionId || "";
    const r = await browserCall("GET", `/browser/get_images/${sid}`, null);
    showBrowserResult(
      `<div class="ok">${r.count} resim bulundu</div>${(r.images || [])
        .map(
          (im) =>
            `<div style="font-size:0.8rem;margin:2px 0;"><img src="${escapeHtml(im.src)}" style="max-width:60px;max-height:60px;border:1px solid var(--border);border-radius:3px;" /> ${escapeHtml(im.alt || "")}</div>`
        )
        .join("")}`
    );
  } catch (e) {}
};
btnBrowserForm.onclick = async () => {
  try {
    const fields = {};
    const pairs = (browserTextEl.value || "").split(",");
    for (const p of pairs) {
      const [k, v] = p.split("=");
      if (k && v) fields[k.trim()] = v.trim();
    }
    const r = await browserCall("POST", "/browser/fill_form", {
      session_id: browserUrlEl.dataset.sessionId || "",
      fields,
    });
    showBrowserResult(`<div class="ok">${r.count} alan dolduruldu</div>`);
  } catch (e) {}
};
btnBrowserDropdown.onclick = async () => {
  try {
    const r = await browserCall("POST", "/browser/select_dropdown", {
      session_id: browserUrlEl.dataset.sessionId || "",
      selector: browserSelectorEl.value,
      value: browserTextEl.value,
    });
    showBrowserResult(`<div class="ok">Seçildi: ${r.value}</div>`);
  } catch (e) {}
};
btnBrowserCheckbox.onclick = async () => {
  try {
    const r = await browserCall("POST", "/browser/check_checkbox", {
      session_id: browserUrlEl.dataset.sessionId || "",
      selector: browserSelectorEl.value,
      checked: true,
    });
    showBrowserResult(`<div class="ok">Onay kutusu: ${r.checked}</div>`);
  } catch (e) {}
};
btnBrowserHover.onclick = async () => {
  try {
    const r = await browserCall("POST", "/browser/hover", {
      session_id: browserUrlEl.dataset.sessionId || "",
      selector: browserSelectorEl.value,
    });
    showBrowserResult(`<div class="ok">Hover: ${r.selector}</div>`);
  } catch (e) {}
};
btnBrowserDragDrop.onclick = async () => {
  try {
    const parts = (browserTextEl.value || "").split("->");
    const r = await browserCall("POST", "/browser/drag_drop", {
      session_id: browserUrlEl.dataset.sessionId || "",
      source: (parts[0] || "").trim(),
      target: (parts[1] || "").trim(),
    });
    showBrowserResult(`<div class="ok">Sürükle-bırak tamam</div>`);
  } catch (e) {}
};
btnBrowserWaitNav.onclick = async () => {
  try {
    const r = await browserCall("POST", "/browser/wait_for_navigation", {
      session_id: browserUrlEl.dataset.sessionId || "",
    });
    showBrowserResult(`<div class="ok">Navege edildi: ${r.url}</div>`);
  } catch (e) {}
};

// ---- Virtual Computer (Özel Sanal Bilgisayar) handlerları ----
async function vcCall(method, path, body) {
  try {
    const opts = { method, headers: { "Content-Type": "application/json" } };
    if (body) opts.body = JSON.stringify(body);
    const resp = await fetch(`${BACKEND_URL}${path}`, opts);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    return await resp.json();
  } catch (err) {
    showVcResult(`<div class="error">Hata: ${err.message}</div>`);
    throw err;
  }
}

btnVcCreate.onclick = async () => {
  try {
    const r = await vcCall("POST", "/virtual-computer/create", {
      name: vcNameEl.value,
      browser_type: vcBrowserTypeEl.value,
    });
    showVcResult(
      `<div class="ok">Oluşturuldu: ${r.name} (${r.id.slice(0, 8)}…)</div>`
    );
    vcNameEl.value = "";
  } catch (e) {}
};
btnVcList.onclick = async () => {
  try {
    const list = await vcCall("GET", "/virtual-computer/list", null);
    const items = list
      .map(
        (c) =>
          `<div style="font-size:0.82rem;margin:4px 0;padding:4px;border:1px solid var(--border);border-radius:4px;background:var(--surface-hover);">
           <strong>${escapeHtml(c.name)}</strong> <span style="opacity:0.7;">${c.id.slice(0,8)}…</span>
           <span style="color:${c.status === 'running' ? '#22c55e' : '#ef4444'};">● ${c.status}</span>
           <span style="float:right;font-size:0.7rem;">${c.browser_type}</span>
           ${c.last_used ? `<div style="font-size:0.7rem;color:var(--text-muted);">Kullanım: ${c.last_used}</div>` : ""}
          </div>`
      )
      .join("") || "<div class='empty'>Hiç sanal bilgisayar yok.</div>";
    showVcResult(`<div class="ok">${list.length} sanal bilgisayar</div>${items}`);
  } catch (e) {}
};
btnVcStart.onclick = async () => {
  try {
    const id = vcIdEl.value.trim();
    if (!id) {
      showVcResult("<div class='error'>Bilgisayar ID'si gereklidir.</div>");
      return;
    }
    const r = await vcCall("POST", `/virtual-computer/${id}/start`, null);
    showVcResult(
      `<div class="ok">Başlatıldı: ${r.name} (${r.status})</div>`
    );
  } catch (e) {}
};
btnVcStop.onclick = async () => {
  try {
    const id = vcIdEl.value.trim();
    if (!id) return;
    const r = await vcCall("POST", `/virtual-computer/${id}/stop`, null);
    showVcResult(`<div class="ok">Durduruldu: ${r.status}</div>`);
  } catch (e) {}
};
btnVcDelete.onclick = async () => {
  try {
    const id = vcIdEl.value.trim();
    if (!id) return;
    if (!confirm("Sanal bilgisayarı silmek istediğinize emin misiniz?")) return;
    await vcCall("DELETE", `/virtual-computer/${id}`, null);
    showVcResult("<div class='ok'>Silindi</div>");
    vcIdEl.value = "";
  } catch (e) {}
};
btnVcScreen.onclick = async () => {
  try {
    const id = vcIdEl.value.trim();
    if (!id) return;
    const r = await vcCall("GET", `/virtual-computer/${id}/screen`, null);
    showVcResult(
      `<div class="ok">Ekran: ${r.url}</div><img src="data:image/png;base64,${r.screenshot_base64}" style="max-width:100%;border:1px solid var(--border);border-radius:4px;margin-top:6px;" />`
    );
  } catch (e) {}
};
btnVcContent.onclick = async () => {
  try {
    const id = vcIdEl.value.trim();
    if (!id) return;
    const r = await vcCall("GET", `/virtual-computer/${id}/content`, null);
    showVcResult(
      `<div class="ok">İçerik: ${r.title}</div><div style="font-size:0.75rem;color:var(--text-muted);max-height:200px;overflow:auto;background:var(--bg);padding:6px;border-radius:4px;">${escapeHtml(r.content || "").slice(0, 500)}…</div>`
    );
  } catch (e) {}
};
btnVcGoto.onclick = async () => {
  try {
    const id = vcIdEl.value.trim();
    if (!id) return;
    const r = await vcCall("POST", `/virtual-computer/${id}/goto`, {
      url: vcInputEl.value,
    });
    showVcResult(`<div class="ok">Gidiş: ${r.url}</div>`);
    vcInputEl.value = "";
  } catch (e) {}
};
btnVcClick.onclick = async () => {
  try {
    const id = vcIdEl.value.trim();
    if (!id) return;
    const r = await vcCall("POST", `/virtual-computer/${id}/click`, {
      selector: vcInputEl.value,
    });
    showVcResult(`<div class="ok">Tıklandı: ${r.selector}</div>`);
    vcInputEl.value = "";
  } catch (e) {}
};
btnVcType.onclick = async () => {
  try {
    const id = vcIdEl.value.trim();
    if (!id) return;
    const r = await vcCall("POST", `/virtual-computer/${id}/type`, {
      selector: vcInputEl.value,
      text: vcNameEl.value,
    });
    showVcResult(`<div class="ok">Yazıldı: ${r.value}</div>`);
    vcInputEl.value = "";
  } catch (e) {}
};

// ---- Sistem paneli handlerları ----
function showSysResult(html) {
  const el = document.getElementById("sysResult");
  if (el) {
    el.style.display = "block";
    el.innerHTML = html;
  }
}
btnSysVersion.onclick = async () => {
  try {
    const r = await httpGet("/system/version");
    showSysResult(`<div class="ok">Versiyon: ${r.version} (${r.name})</div>`);
  } catch (e) {
    showSysResult(`<div class="error">Hata: ${e.message}</div>`);
  }
};
btnSysUptime.onclick = async () => {
  try {
    const r = await httpGet("/system/uptime");
    showSysResult(`<div class="ok">Çalışma süresi: ${r.uptime_sec} saniye</div>`);
  } catch (e) {
    showSysResult(`<div class="error">Hata: ${e.message}</div>`);
  }
};
btnSysBackup.onclick = async () => {
  try {
    const r = await httpPost("/system/backup", {});
    showSysResult(
      `<div class="ok">Yedek yolu: ${r.backup_path} (var: ${r.exists})</div>`
    );
  } catch (e) {
    showSysResult(`<div class="error">Hata: ${e.message}</div>`);
  }
};
btnSysClear.onclick = async () => {
  if (!confirm("Tüm sohbetleri silmek istediğinize emin misiniz?")) return;
  try {
    const r = await httpPost("/system/clear_all", {});
    showSysResult(`<div class="ok">${r.cleared} sohbet temizlendi</div>`);
    await loadSessions();
    renderMessages([]);
  } catch (e) {
    showSysResult(`<div class="error">Hata: ${e.message}</div>`);
  }
};
btnSysLogs.onclick = async () => {
  try {
    const r = await httpGet("/system/logs?lines=20");
    showSysResult(`<div class="ok">Kayıt sayısı: ${r.lines}</div><pre>${JSON.stringify(r.logs, null, 2)}</pre>`);
  } catch (e) {
    showSysResult(`<div class="error">Hata: ${e.message}</div>`);
  }
};
btnSysFlags.onclick = async () => {
  try {
    const r = await httpGet("/system/feature_flags");
    const flags = Object.entries(r)
      .map(([k, v]) => `• ${k}: ${v}`)
      .join("<br>");
    showSysResult(`<div class="ok">${flags}</div>`);
  } catch (e) {
    showSysResult(`<div class="error">Hata: ${e.message}</div>`);
  }
};
btnSysError.onclick = async () => {
  try {
    const r = await httpPost("/system/error_report", {
      report: { source: "frontend", time: new Date().toISOString() },
    });
    showSysResult(`<div class="ok">Hata raporu alındı: ${r.report_id}</div>`);
  } catch (e) {
    showSysResult(`<div class="error">Hata: ${e.message}</div>`);
  }
};

// ---- Oturum kontrolü handlerları ----
function showSessionResult(html) {
  const el = document.getElementById("sessionResult");
  if (el) {
    el.style.display = "block";
    el.innerHTML = html;
  }
}
btnClone.onclick = async () => {
  if (!currentSessionId) {
    showSessionResult("<div class='error'>Önce bir sohbet seçin.</div>");
    return;
  }
  try {
    const r = await httpPost(`/chat/session/${currentSessionId}/clone`, {
      new_title: cloneTitleEl.value || undefined,
    });
    showSessionResult(`<div class="ok">Kloon oluşturuldu: ${r.new_session_id.slice(0, 8)}…</div>`);
    await loadSessions();
  } catch (e) {
    showSessionResult(`<div class="error">Hata: ${e.message}</div>`);
  }
};
btnStats.onclick = async () => {
  if (!currentSessionId) {
    showSessionResult("<div class='error'>Önce bir sohbet seçin.</div>");
    return;
  }
  try {
    const r = await httpGet(`/chat/session/${currentSessionId}/stats`);
    showSessionResult(
      `<div class="ok">Mesaj: ${r.message_count} (kullanıcı: ${r.user_messages}, ajan: ${r.agent_messages}), sabit: ${r.pinned}, yıldız: ${r.starred}</div>`
    );
  } catch (e) {
    showSessionResult(`<div class="error">Hata: ${e.message}</div>`);
  }
};
btnBulkExport.onclick = async () => {
  try {
    const r = await httpGet("/chat/session/bulk_export");
    const blob = new Blob([JSON.stringify(r, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "tum_sohbetler.json";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    showSessionResult(`<div class="ok">${r.session_count} sohbet dışa aktarıldı</div>`);
  } catch (e) {
    showSessionResult(`<div class="error">Hata: ${e.message}</div>`);
  }
};
btnSetTags.onclick = async () => {
  if (!currentSessionId) return;
  const tags = sessionTagsEl.value.split(",").map((t) => t.trim()).filter(Boolean);
  try {
    const r = await httpPost(`/chat/session/${currentSessionId}/tags`, { tags });
    showSessionResult(`<div class="ok">Etiketler: ${r.tags.join(", ")}</div>`);
    await loadSessions();
  } catch (e) {
    showSessionResult(`<div class="error">Hata: ${e.message}</div>`);
  }
};
btnSetColor.onclick = async () => {
  if (!currentSessionId) return;
  try {
    const r = await httpPost(`/chat/session/${currentSessionId}/color`, { color: sessionColorEl.value });
    showSessionResult(`<div class="ok">Renk: ${r.color}</div>`);
    await loadSessions();
  } catch (e) {
    showSessionResult(`<div class="error">Hata: ${e.message}</div>`);
  }
};
btnSetFolder.onclick = async () => {
  if (!currentSessionId) return;
  try {
    const r = await httpPost(`/chat/session/${currentSessionId}/folder`, { folder: sessionFolderEl.value });
    showSessionResult(`<div class="ok">Klasör: ${r.folder}</div>`);
    await loadSessions();
  } catch (e) {
    showSessionResult(`<div class="error">Hata: ${e.message}</div>`);
  }
};

// ---- Klavye kısayolları modal ----
btnKeyboard.onclick = () => keyboardDialog.showModal();
btnKeyboardClose.onclick = () => keyboardDialog.close();

// ---- Mesaj işlemleri (yıldızla/kopyala/ilerle/yanıtla) ----
if (!window.app) window.app = {};
window.app.toggleStar = async function (index) {
  if (!currentSessionId) return;
  try {
    await httpPost(`/chat/message/${currentSessionId}/${index}/star`, {});
    const messages = await httpGet(`/chat/history/${currentSessionId}`);
    renderMessages(messages);
  } catch (e) {
    setStatus("Yıldızlama başarısız: " + e.message);
  }
};
window.app.copyMessage = async function (index) {
  if (!currentSessionId) return;
  try {
    await httpPost(`/chat/message/${currentSessionId}/${index}/copy`, {});
    const messages = await httpGet(`/chat/history/${currentSessionId}`);
    renderMessages(messages);
    showToast("Mesaj kopyalandı");
  } catch (e) {
    setStatus("Kopyalama başarısız: " + e.message);
  }
};
window.app.forwardMessage = async function (index) {
  if (!currentSessionId) return;
  const target = prompt("Hedef oturum ID'sini girin:");
  if (!target) return;
  try {
    await httpPost(`/chat/message/${currentSessionId}/${index}/forward`, {
      target_session_id: target,
    });
    showToast("Mesaj iletildi");
  } catch (e) {
    setStatus("İletme başarısız: " + e.message);
  }
};
window.app.replyMessage = async function (index) {
  if (!currentSessionId) return;
  const text = prompt("Yanıtınızı yazın:");
  if (!text) return;
  try {
    await httpPost(`/chat/message/${currentSessionId}/${index}/reply`, {
      content: text,
    });
    const messages = await httpGet(`/chat/history/${currentSessionId}`);
    renderMessages(messages);
    showToast("Yanıt eklendi");
  } catch (e) {
    setStatus("Yanıt eklenemedi: " + e.message);
  }
};

// ---- Bildirim/toast yardımcıları ----
function showToast(msg, type = "info") {
  let toast = document.getElementById("grok-toast");
  if (!toast) {
    toast = document.createElement("div");
    toast.id = "grok-toast";
    document.body.appendChild(toast);
  }
  toast.textContent = msg;
  toast.className = `grok-toast ${type} show`;
  setTimeout(() => {
    toast.classList.remove("show");
  }, 3000);
}
