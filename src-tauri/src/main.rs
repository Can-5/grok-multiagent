#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use serde::{Deserialize, Serialize};
use std::sync::Arc;
use tauri::command;
use tokio::sync::Mutex;

const PYTHON_BACKEND_URL: &str = "http://127.0.0.1:8000";

#[derive(Clone, Serialize)]
struct AgentInfo {
    name: String,
    agent_type: String,
}

#[derive(Deserialize)]
struct ChatRequest {
    message: String,
    agent_name: Option<String>,
}

#[derive(Serialize)]
struct ChatResponse {
    reply: String,
    agent_used: String,
}

struct BackendClient {
    client: reqwest::Client,
}

#[command]
async fn send_message(message: String, agent_name: Option<String>) -> Result<ChatResponse, String> {
    let client = reqwest::Client::new();
    let payload = serde_json::json!({
        "message": message,
        "agent_name": agent_name
    });

    let resp = client
        .post(format!("{}/chat", PYTHON_BACKEND_URL))
        .json(&payload)
        .send()
        .await
        .map_err(|e| format!("backend bağlantı hatası: {}", e))?;

    if !resp.status().is_success() {
        return Err(format!("backend hata kodu: {}", resp.status()));
    }

    let body: ChatResponse = resp.json().await.map_err(|e| format!("yanıt ayrıştırma hatası: {}", e))?;
    Ok(body)
}

#[command]
async fn list_agents() -> Result<Vec<AgentInfo>, String> {
    let client = reqwest::Client::new();

    let resp = client
        .get(format!("{}/agents", PYTHON_BACKEND_URL))
        .send()
        .await
        .map_err(|e| format!("backend bağlantı hatası: {}", e))?;

    if !resp.status().is_success() {
        return Err(format!("backend hata kodu: {}", resp.status()));
    }

    let agents: Vec<AgentInfo> = resp.json().await.map_err(|e| format!("yanıt ayrıştırma hatası: {}", e))?;
    Ok(agents)
}

fn main() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![send_message, list_agents])
        .run(tauri::generate_context!())
        .expect("hata: Tauri uygulaması çalıştırılamadı");
}
