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

let currentAgent = "supervisor"; // seçilen ajan
let agents = []; // {name, agent_type}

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

function setStatus(text) {
  if (statusEl) statusEl.textContent = text;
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
      // Tüm öğelerin aktif stilini kaldır
      [...agentListEl.children].forEach((c) => (c.style.background = ""));
      item.style.background = "#8b5cf6";
      item.style.color = "white";
    };
    agentListEl.appendChild(item);
  });
}

// Varsayılan olarak süpervizör seçili olarak işaretle
function markSupervisorActive() {
  [...agentListEl.children].forEach((c) => {
    if (c.textContent && c.textContent.startsWith("supervisor")) {
      c.style.background = "#8b5cf6";
      c.style.color = "white";
    }
  });
}

// ---- Mesaj gönder ----
async function sendMessage(e) {
  e.preventDefault();
  const text = messageInput.value.trim();
  if (!text) return;

  addMessage(text, "user");
  messageInput.value = "";
  setStatus("Ajan yanıtlıyor...");

  try {
    const result = await tauriInvoke("send_message", {
      message: text,
      agent_name: currentAgent,
    });
    addMessage(result.reply, "agent", `Ajan: ${result.agent_used}`);
    setStatus("Hazır");
  } catch (err) {
    console.error(err);
    addMessage("Hata: " + err.message, "agent");
    setStatus("Hata oluştu");
  }
}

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
    // Backend'e özelajan kaydetme isteği (POST /agents/custom)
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
    setStatus("Yeniajan oluşturuldu");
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

loadAgents().then(markSupervisorActive);
