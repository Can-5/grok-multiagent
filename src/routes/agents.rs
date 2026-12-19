//! Ajan route'lari: /agents, /agents/custom

use axum::{
    extract::{State, Json},
    http::StatusCode,
};
use serde_json::{json, Value};
use std::sync::Arc;
use rusqlite::params;

use crate::{db, models::{AgentInfo, CustomAgentRequest}, state::AppState};

fn err(status: StatusCode, detail: &str) -> (StatusCode, Json<Value>) {
    (status, Json(json!({"detail": detail})))
}

pub async fn list_agents(State(state): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let agents = match tokio::task::spawn_blocking(move || -> Result<Vec<AgentInfo>, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let mut stmt = conn.prepare("SELECT id, name, role, system_prompt, provider, model, api_key, created_at FROM agents ORDER BY name")?;
        let rows = stmt.query_map([], |row| {
            Ok(AgentInfo {
                id: row.get(0)?, name: row.get(1)?, role: row.get(2)?, system_prompt: row.get(3)?,
                provider: row.get(4)?, model: row.get(5)?, configured: !row.get::<_, String>(6)?.is_empty(),
            })
        })?;
        let mut out = Vec::new();
        for r in rows { out.push(r?); }
        Ok(out)
    }).await {
        Ok(Ok(a)) => a,
        Ok(Err(e)) => return err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => return err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    };
    (StatusCode::OK, Json(json!(agents)))
}

pub async fn create_custom_agent(
    State(state): State<Arc<AppState>>,
    Json(req): Json<CustomAgentRequest>,
) -> (StatusCode, Json<Value>) {
    if req.name.trim().is_empty() {
        return err(StatusCode::BAD_REQUEST, "Ajan ismi bos olamaz.");
    }
    if req.role.trim().is_empty() {
        return err(StatusCode::BAD_REQUEST, "Agent rolu bos olamaz.");
    }
    if req.system_prompt.trim().is_empty() {
        return err(StatusCode::BAD_REQUEST, "Agent sistem talimati bos olamaz.");
    }
    let db = state.db.clone();
    let id = db::new_id();
    let now = db::now_iso();
    let provider = req.provider.clone().unwrap_or_else(|| "mock".to_string());
    let model = req.model.clone().unwrap_or_else(|| "mock".to_string());
    let name = req.name.clone();
    let role = req.role.clone();
    let system_prompt = req.system_prompt.clone();
    match tokio::task::spawn_blocking(move || -> Result<AgentInfo, rusqlite::Error> {
        let conn = db.lock().unwrap();
        conn.execute(
            "INSERT INTO agents (id, name, role, system_prompt, provider, model, api_key, created_at) VALUES (?1,?2,?3,?4,?5,?6,?7,?8)",
            params![id, name, role, system_prompt, provider, model, "", now],
        )?;
        Ok(AgentInfo { id, name, role, system_prompt, provider, model, configured: false })
    }).await {
        Ok(Ok(agent)) => (StatusCode::OK, Json(json!(agent))),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub fn seed_default_agents(conn: &rusqlite::Connection) -> rusqlite::Result<()> {
    let count: i64 = conn.query_row("SELECT count(*) FROM agents", [], |r| r.get(0))?;
    if count > 0 {
        return Ok(());
    }
    let now = db::now_iso();
    let agents = [
        ("supervisor", "Musteri Hizmetleri Supervizoru", "Sen bir supervizor ajansin. Diger uzman ajanlari yonlendirirsin."),
        ("code", "Yazilim Gelistirici Uzmani", "Sen kod yazma, hata ayiklama ve yazilim mimarisi konularinda uzman bir ajansin."),
        ("research", "Arastirma Uzmani", "Sen web ve bilgi kaynaklarindan arastirma yapip ozetler sunan bir ajansin."),
        ("writer", "Yazar / Icerik Uzmani", "Sen makale, hikaye ve icerik olusturma konularinda yetenekli bir ajansin."),
        ("analyst", "Veri Analisti", "Sen verileri analiz edip rapor hazirlayan ve insight ureten bir ajansin."),
        ("system", "Sistem Ajani", "Sistem islemleri ve ayarlarla ilgili yardimci olan ajan."),
    ];
    for (name, role, prompt) in agents {
        conn.execute(
            "INSERT INTO agents (id, name, role, system_prompt, provider, model, api_key, created_at) VALUES (?1,?2,?3,?4,?5,?6,?7,?8)",
            params![db::new_id(), name, role, prompt, "mock", "mock", "", now],
        )?;
    }
    Ok(())
}
