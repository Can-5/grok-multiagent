"use strict";

// ---- Tauri / backend bağlantısı ----
// Tauri içinde window.__TAURI__.invoke kullanılır; yoksa doğrudan HTTP fallback.
const BACKEND_URL = "http://127.0.0.1:8000";

async function tauriInvoke(cmd, args) {
  if (window.__TAURI__ && window.__TAURI__.invoke) {
    return window.__TAURI__.invoke(cmd, args);
  }
  // Fallback: doğrudan Python backend'e HTTP istek
  if (cmd === "list_agents") {
    const resp = await fetch(`${BACKEND_URL}/agents`);
    return resp.json();
  }
  if (cmd === "send_message") {
    const resp = await fetch(`${BACKEND_URL}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(args),
    });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    return resp.json();
  }
  throw new Error(`Bilinmeyen komut: ${cmd}`);
}

async function httpGet(path) {
  const resp = await fetch(`${BACKEND_URL}${path}`);
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return resp.json();
}

async function httpDelete(path) {
  const resp = await fetch(`${BACKEND_URL}${path}`, { method: "DELETE" });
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

// ---- DOM elementler ----
const messagesEl = document.getElementById("messages");
const messageInput = document.getElementById("messageInput");
const chatForm = document.getElementById("chatForm");
const agentListEl = document.getElementById("agentList");
const selectedAgentEl = document.getElementById("selectedAgent");
const statusEl = document.getElementById("status");
const newAgentDialog = document.getElementById("newAgentDialog");
const newAgentForm = document.getElementById("newAgentForm");
const btnNewAgent = document.getElementById("btnNewAgent");
const btnCancel = document.getElementById("btnCancel");

// Sohbet geçmişi UI
const btnNewSession = document.getElementById("btnNewSession");
const sessionSearch = document.getElementById("sessionSearch");
const sessionListEl = document.getElementById("sessionList");
const btnExportSession = document.getElementById("btnExportSession");
const btnDeleteSession = document.getElementById("btnDeleteSession");

let currentAgent = "supervisor"; // seçilen ajan
let agents = []; // {name, agent_type}
let currentSessionId = null; // seçili sohbet oturumu
let sessions = []; // {id, title, agent_name, created_at, updated_at, message_count}

// ---- Yardımcılar ----
function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

function addMessage(text, sender, meta) {
  const div = document.createElement("div");
  div.className = `message ${sender}`;
  div.innerHTML = escapeHtml(text);
  if (meta) {
    const m = document.createElement("div");
    m.className = "message meta";
    m.textContent = meta;
    div.appendChild(m);
  }
  messagesEl.appendChild(div);
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

function renderMessages(messages) {
  messagesEl.innerHTML = "";
  if (!messages || messages.length === 0) {
    const empty = document.createElement("div");
    empty.className = "empty-history";
    empty.textContent = "Henüz mesaj yok. Bir mesaj yazarak başlayın.";
    messagesEl.appendChild(empty);
    return;
  }
  for (const m of messages) {
    if (m.role === "user") {
      addMessage(m.content, "user", "Siz");
    } else {
      addMessage(m.content, "agent", `Ajan: ${m.agent || currentAgent}`);
    }
  }
}

function setStatus(text) {
  if (statusEl) statusEl.textContent = text;
}

function updateSessionActions() {
  const has = !!currentSessionId;
  btnExportSession.disabled = !has;
  btnDeleteSession.disabled = !has;
}

// ---- Ajan listesini yükle ----
async function loadAgents() {
  try {
    agents = await tauriInvoke("list_agents", {});
    renderAgentList();
    setStatus("Bağlantı hazır");
  } catch (err) {
    console.error(err);
    setStatus("Bağlantı hatası: " + err.message);
    // Yerel olarak varsayılan ajanları göster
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

function markSupervisorActive() {
  [...agentListEl.children].forEach((c) => {
    if (c.textContent && c.textContent.startsWith("supervisor")) {
      c.style.background = "#8b5cf6";
      c.style.color = "white";
    }
  });
}

// ---- Sohbet oturumları ----
async function loadSessions() {
  try {
    sessions = await httpGet("/chat/sessions");
    renderSessionList();
  } catch (err) {
    console.error("Oturumlar yüklenemedi:", err);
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
    empty.className = "empty-history";
    empty.textContent = "Sohbet bulunamadı.";
    sessionListEl.appendChild(empty);
    return;
  }

  filtered.forEach((s) => {
    const item = document.createElement("div");
    item.className = `session-item${currentSessionId === s.id ? " active" : ""}`;
    item.title = s.title || "Yeni sohbet";
    item.innerHTML = `
      <div class="session-title">${escapeHtml(s.title || "Yeni sohbet")}</div>
      <div class="session-meta">${escapeHtml(s.agent_name || "supervisor")} • ${s.message_count} mesaj</div>
    `;
    item.onclick = () => loadSession(s.id);
    sessionListEl.appendChild(item);
  });
}

async function newSession() {
  currentSessionId = null;
  messageInput.disabled = false;
  selectedAgentEl.textContent = currentAgent;
  renderMessages([]);
  renderSessionList();
  updateSessionActions();
  setStatus("Yeni sohbet başlatıldı");
  messageInput.focus();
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
    console.error(err);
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
    a.download = resp.headers.get("content-disposition") || "sohbet.json";
    const match = a.download.match(/filename="(.+)"/);
    if (match) a.download = match[1];
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    setStatus("Sohbet dışa aktarıldı");
  } catch (err) {
    console.error(err);
    setStatus("Dışa aktarma başarısız: " + err.message);
  }
}

function formatDate(iso) {
  if (!iso) return "";
  try {
    return new Date(iso).toLocaleString("tr-TR", {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch (e) {
    return iso;
  }
}

// ---- Mesaj gönder ----
async function sendMessage(e) {
  e.preventDefault();
  const text = messageInput.value.trim();
  if (!text) return;

  addMessage(text, "user", "Siz");
  messageInput.value = "";
  setStatus("Ajan yanıtlıyor...");

  try {
    const result = await tauriInvoke("send_message", {
      message: text,
      agent_name: currentAgent,
      session_id: currentSessionId || undefined,
    });
    currentSessionId = result.session_id || currentSessionId;
    addMessage(result.reply, "agent", `Ajan: ${result.agent_used}`);
    setStatus("Hazır");
    await loadSessions();
    renderSessionList();
    updateSessionActions();
    messageInput.focus();
  } catch (err) {
    console.error(err);
    addMessage("Hata: " + err.message, "agent");
    setStatus("Hata oluştu");
  }
}

// ---- Sohbette ara ----
sessionSearch.addEventListener("input", renderSessionList);

// ---- Yeni pencere / session ----
btnNewSession.onclick = newSession;
btnExportSession.onclick = exportCurrentSession;
btnDeleteSession.onclick = deleteCurrentSession;

// ---- Özelajan modal ----
btnNewAgent.onclick = () => newAgentDialog.showModal();
btnCancel.onclick = () => newAgentDialog.close();

newAgentForm.onsubmit = async (e) => {
  e.preventDefault();
  const formData = new FormData(newAgentForm);
  const payload = {
    name: formData.get("name"),
    role: formData.get("role"),
    purpose: formData.get("purpose"),
    system_prompt: formData.get("system_prompt"),
    provider: formData.get("provider"),
    model: formData.get("model") || "default",
    api_key: formData.get("api_key") || "",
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

// ---- Başlat ----
chatForm.onsubmit = sendMessage;
messageInput.onkeypress = (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendMessage(e);
  }
};

Promise.all([loadAgents(), loadSessions()]).then(() => {
  markSupervisorActive();
  newSession();
});
