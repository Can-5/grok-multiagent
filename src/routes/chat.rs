//! Sohbet route'lari: /chat, /chat/sessions, /chat/history, mesaj islemleri vb.

use axum::{
    extract::{Path, State, Query},
    http::StatusCode,
    Json,
};
use serde_json::{json, Value};
use serde::Deserialize;
use std::sync::Arc;
use rusqlite::params;

use crate::{db, models::*, state::AppState};

fn err_response(status: StatusCode, detail: &str) -> (StatusCode, Json<Value>) {
    (status, Json(json!({"detail": detail})))
}

async fn db_call<F, R>(f: F) -> Result<R, String>
where
    F: FnOnce() -> Result<R, rusqlite::Error> + Send + 'static,
    R: Send + 'static,
{
    match tokio::task::spawn_blocking(f).await {
        Ok(r) => r.map_err(|e| e.to_string()),
        Err(e) => Err(e.to_string()),
    }
}

/// POST /chat
pub async fn chat(
    State(state): State<Arc<AppState>>,
    Json(req): Json<ChatRequest>,
) -> (StatusCode, Json<Value>) {
    let message = req.message.trim().to_string();
    if message.is_empty() {
        return err_response(StatusCode::BAD_REQUEST, "Mesaj bos olamaz.");
    }

    // ---- Slash komutlari ----
    if message.starts_with('/') {
        return handle_slash_command(&message, req.session_id.clone(), state.db.clone()).await;
    }

    let db = state.db.clone();
    let agent_name = req.agent_name.clone().unwrap_or_else(|| "supervisor".to_string());
    let session_id = req.session_id.clone().unwrap_or_else(db::new_id);
    let message_clone = message.clone();
    let session_id_clone = session_id.clone();
    let agent_name_clone = agent_name.clone();
    let result = db_call(move || -> Result<(String, String), rusqlite::Error> {
        let conn = db.lock().unwrap();
        let agent_exists: bool = conn
            .query_row("SELECT count(*) FROM agents WHERE name = ?1", params![&agent_name_clone], |r| r.get::<_, i64>(0))? > 0;
        if !agent_exists {
            conn.execute(
                "INSERT OR IGNORE INTO agents (id, name, role, system_prompt, provider, model, api_key, created_at) VALUES (?1,?2,?3,?4,?5,?6,?7,?8)",
                params![db::new_id(), "supervisor", "Supervizor", "Varsayilan supervizor.", "mock", "mock", "", db::now_iso()],
            )?;
        }
        let sess_count: i64 = conn.query_row("SELECT count(*) FROM sessions WHERE id = ?1", params![&session_id_clone], |r| r.get(0))?;
        if sess_count == 0 {
            conn.execute(
                "INSERT INTO sessions (id, title, agent_name, created_at, updated_at, message_count) VALUES (?1,?2,?3,?4,?5,0)",
                params![&session_id_clone, "Yeni Sohbet", &agent_name_clone, db::now_iso(), db::now_iso()],
            )?;
        }
        let reply = format!("{agent_name}: '{message}' mesajini aldim. (Rust mock yaniti)");
        let now = db::now_iso();
        conn.execute(
            "INSERT INTO messages (id, session_id, role, content, agent_name, created_at) VALUES (?1,?2,?3,?4,?5,?6)",
            params![db::new_id(), &session_id_clone, "user", &message_clone, "", now],
        )?;
        conn.execute(
            "INSERT INTO messages (id, session_id, role, content, agent_name, created_at) VALUES (?1,?2,?3,?4,?5,?6)",
            params![db::new_id(), &session_id_clone, "assistant", &reply, &agent_name_clone, now],
        )?;
        conn.execute(
            "UPDATE sessions SET updated_at = ?1, message_count = message_count + 2 WHERE id = ?2",
            params![now, &session_id_clone],
        )?;
        Ok((reply, agent_name))
    }).await;
    match result {
        Ok((reply, used)) => (StatusCode::OK, Json(json!({"reply": reply, "agent_used": used, "session_id": session_id}))),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

/// GET /chat/sessions
pub async fn list_chat_sessions(State(state): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    match db_call(move || -> Result<Vec<SessionInfo>, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let mut stmt = conn.prepare("SELECT id, title, agent_name, created_at, updated_at, message_count FROM sessions WHERE archived = 0 ORDER BY updated_at DESC")?;
        let rows = stmt.query_map([], |row| {
            Ok(SessionInfo {
                id: row.get(0)?, title: row.get(1)?, agent_name: row.get(2)?,
                created_at: row.get(3)?, updated_at: row.get(4)?, message_count: row.get(5)?,
            })
        })?;
        let mut out = Vec::new();
        for r in rows { out.push(r?); }
        Ok(out)
    }).await {
        Ok(sessions) => (StatusCode::OK, Json(json!(sessions))),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

/// GET /chat/search?q=...
pub async fn search_chat(
    State(state): State<Arc<AppState>>,
    Query(params): Query<SearchChatRequest>,
) -> (StatusCode, Json<Value>) {
    let q = match &params.q {
        Some(q) if !q.trim().is_empty() => q.clone(),
        _ => return err_response(StatusCode::BAD_REQUEST, "Arama terimi gerekli."),
    };
    let db = state.db.clone();
    let session_filter = params.session_id.clone();
    match db_call(move || -> Result<Vec<Message>, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let like = format!("%{}%", q);
        let sql = match &session_filter {
            Some(_) => "SELECT id, session_id, role, content, agent_name, created_at, reactions, pinned, starred FROM messages WHERE content LIKE ?1 AND session_id = ?2 ORDER BY created_at".to_string(),
            None => "SELECT id, session_id, role, content, agent_name, created_at, reactions, pinned, starred FROM messages WHERE content LIKE ?1 ORDER BY created_at DESC".to_string(),
        };
        let mut stmt = conn.prepare(&sql)?;
        let rows = match &session_filter {
            Some(sid) => stmt.query_map(params![like, sid], map_message)?,
            None => stmt.query_map(params![like], map_message)?,
        };
        let mut out = Vec::new();
        for r in rows { out.push(r?); }
        Ok(out)
    }).await {
        Ok(m) => (StatusCode::OK, Json(json!(m))),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

fn map_message(row: &rusqlite::Row) -> rusqlite::Result<Message> {
    let reactions: Option<String> = row.get(6).ok();
    Ok(Message {
        id: row.get(0)?, session_id: row.get(1)?, role: row.get(2)?, content: row.get(3)?,
        agent_name: row.get(4)?, created_at: row.get(5)?,
        reactions: reactions.and_then(|s| serde_json::from_str(&s).ok()).unwrap_or(Value::Null),
        pinned: row.get::<_, i64>(7)? > 0,
        starred: row.get::<_, i64>(8)? > 0,
    })
}

/// GET /chat/history/{session_id}
pub async fn chat_history(
    State(state): State<Arc<AppState>>,
    Path(session_id): Path<String>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let session_id_clone = session_id.clone();
    match db_call(move || -> Result<Vec<Message>, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let mut stmt = conn.prepare("SELECT id, session_id, role, content, agent_name, created_at, reactions, pinned, starred FROM messages WHERE session_id = ?1 ORDER BY created_at ASC")?;
        let rows = stmt.query_map(params![session_id_clone], map_message)?;
        let mut out = Vec::new();
        for r in rows { out.push(r?); }
        Ok(out)
    }).await {
        Ok(m) => (StatusCode::OK, Json(json!(m))),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

/// GET /chat/export/{session_id}
pub async fn export_chat(
    State(state): State<Arc<AppState>>,
    Path(session_id): Path<String>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let session_id_clone = session_id.clone();
    match db_call(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let mut stmt = conn.prepare("SELECT id, session_id, role, content, agent_name, created_at, reactions, pinned, starred FROM messages WHERE session_id = ?1 ORDER BY created_at ASC")?;
        let rows = stmt.query_map(params![session_id_clone], map_message)?;
        let mut out = Vec::new();
        for r in rows { out.push(r?); }
        Ok(json!({"session_id": session_id, "messages": out, "count": out.len()}))
    }).await {
        Ok(v) => (StatusCode::OK, Json(v)),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

/// DELETE /chat/session/{session_id}
pub async fn delete_chat_session(
    State(state): State<Arc<AppState>>,
    Path(session_id): Path<String>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let session_id_clone = session_id.clone();
    match db_call(move || -> Result<bool, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let changed = conn.execute("DELETE FROM sessions WHERE id = ?1", params![session_id_clone])?;
        Ok(changed > 0)
    }).await {
        Ok(deleted) => (StatusCode::OK, Json(json!({"deleted": deleted}))),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

/// POST /chat/session/{session_id}/title
pub async fn rename_chat_session(
    State(state): State<Arc<AppState>>,
    Path(session_id): Path<String>,
    Json(req): Json<SessionTitleRequest>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let session_id_clone = session_id.clone();
    match db_call(move || -> Result<(), rusqlite::Error> {
        let conn = db.lock().unwrap();
        conn.execute(
            "UPDATE sessions SET title = ?1, updated_at = ?2 WHERE id = ?3",
            params![req.title.trim(), db::now_iso(), session_id_clone],
        )?;
        Ok(())
    }).await {
        Ok(()) => (StatusCode::OK, Json(json!({"status": "ok"}))),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

/// POST /chat/broadcast
pub async fn broadcast_message(
    State(_state): State<Arc<AppState>>,
    Json(req): Json<BroadcastRequest>,
) -> (StatusCode, Json<Value>) {
    (StatusCode::OK, Json(json!([{"agent": "system", "content": format!("Yayinlandi: {}", req.message)}])))
}

/// POST /chat/session/{session_id}/archive
pub async fn archive_session(
    State(state): State<Arc<AppState>>,
    Path(session_id): Path<String>,
    Json(req): Json<SessionArchiveRequest>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let session_id_clone = session_id.clone();
    match db_call(move || -> Result<(), rusqlite::Error> {
        let conn = db.lock().unwrap();
        conn.execute(
            "UPDATE sessions SET archived = ?1, updated_at = ?2 WHERE id = ?3",
            params![if req.archived { 1 } else { 0 }, db::now_iso(), session_id_clone],
        )?;
        Ok(())
    }).await {
        Ok(()) => (StatusCode::OK, Json(json!({"status": "ok"}))),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

/// POST /chat/session/{session_id}/favorite
pub async fn favorite_session(
    State(state): State<Arc<AppState>>,
    Path(session_id): Path<String>,
    Json(req): Json<SessionFavoriteRequest>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let session_id_clone = session_id.clone();
    match db_call(move || -> Result<(), rusqlite::Error> {
        let conn = db.lock().unwrap();
        conn.execute(
            "UPDATE sessions SET favorite = ?1, updated_at = ?2 WHERE id = ?3",
            params![if req.favorite { 1 } else { 0 }, db::now_iso(), session_id_clone],
        )?;
        Ok(())
    }).await {
        Ok(()) => (StatusCode::OK, Json(json!({"status": "ok"}))),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

// ------ Mesaj islemleri ------

#[derive(Debug, Deserialize)]
pub struct EditMessageRequest { pub content: String }

pub async fn edit_chat_message(
    State(state): State<Arc<AppState>>,
    Path((session_id, index)): Path<(String, usize)>,
    Json(req): Json<EditMessageRequest>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let session_id_clone = session_id.clone();
    match db_call(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let row: Option<String> = conn.query_row(
            "SELECT id FROM messages WHERE session_id = ?1 ORDER BY created_at ASC LIMIT 1 OFFSET ?2",
            params![session_id_clone, index], |r| r.get(0),
        ).ok();
        let id = match row { Some(id) => id, None => return Ok(json!({"detail": "Mesaj bulunamadi"})) };
        conn.execute("UPDATE messages SET content = ?1 WHERE id = ?2", params![req.content, id])?;
        Ok(json!({"status": "ok", "id": id}))
    }).await {
        Ok(v) => (StatusCode::OK, Json(v)),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

pub async fn delete_chat_message(
    State(state): State<Arc<AppState>>,
    Path((session_id, index)): Path<(String, usize)>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let session_id_clone = session_id.clone();
    match db_call(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let row: Option<String> = conn.query_row(
            "SELECT id FROM messages WHERE session_id = ?1 ORDER BY created_at ASC LIMIT 1 OFFSET ?2",
            params![session_id_clone, index], |r| r.get(0),
        ).ok();
        let id = match row { Some(id) => id, None => return Ok(json!({"detail": "Mesaj bulunamadi"})) };
        conn.execute("DELETE FROM messages WHERE id = ?1", params![id])?;
        Ok(json!({"status": "deleted", "id": id}))
    }).await {
        Ok(v) => (StatusCode::OK, Json(v)),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

#[derive(Debug, Deserialize)]
pub struct ReactionRequest { pub reaction: String }

pub async fn toggle_chat_reaction(
    State(state): State<Arc<AppState>>,
    Path((session_id, index)): Path<(String, usize)>,
    Json(req): Json<ReactionRequest>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let session_id_clone = session_id.clone();
    match db_call(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let row: Option<(String, String)> = conn.query_row(
            "SELECT id, reactions FROM messages WHERE session_id = ?1 ORDER BY created_at ASC LIMIT 1 OFFSET ?2",
            params![session_id_clone, index], |r| Ok((r.get(0)?, r.get(1)?)),
        ).ok();
        let (id, reactions_str) = match row { Some((id, r)) => (id, r), None => return Ok(json!({"detail": "Mesaj bulunamadi"})) };
        let mut reactions: Value = serde_json::from_str(&reactions_str).unwrap_or(Value::Object(Default::default()));
        let map = reactions.as_object_mut().unwrap();
        let count = map.get(&req.reaction).and_then(|v| v.as_i64()).unwrap_or(0);
        map.insert(req.reaction.clone(), Value::Number((count + 1).into()));
        conn.execute("UPDATE messages SET reactions = ?1 WHERE id = ?2", params![serde_json::to_string(&reactions).unwrap(), id])?;
        Ok(json!({"status": "ok", "reactions": reactions}))
    }).await {
        Ok(v) => (StatusCode::OK, Json(v)),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

pub async fn toggle_chat_pin(
    State(state): State<Arc<AppState>>,
    Path((session_id, index)): Path<(String, usize)>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let session_id_clone = session_id.clone();
    match db_call(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let row: Option<(String, i64)> = conn.query_row(
            "SELECT id, pinned FROM messages WHERE session_id = ?1 ORDER BY created_at ASC LIMIT 1 OFFSET ?2",
            params![session_id_clone, index], |r| Ok((r.get(0)?, r.get(1)?)),
        ).ok();
        let (id, pinned) = match row { Some((id, p)) => (id, p), None => return Ok(json!({"detail": "Mesaj bulunamadi"})) };
        let new_val = if pinned > 0 { 0 } else { 1 };
        conn.execute("UPDATE messages SET pinned = ?1 WHERE id = ?2", params![new_val, id])?;
        Ok(json!({"status": "ok", "pinned": new_val > 0}))
    }).await {
        Ok(v) => (StatusCode::OK, Json(v)),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

#[derive(Debug, Deserialize)]
pub struct ReplyRequest { pub content: String }

pub async fn reply_chat_message(
    State(state): State<Arc<AppState>>,
    Path((session_id, index)): Path<(String, usize)>,
    Json(req): Json<ReplyRequest>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let session_id_clone = session_id.clone();
    match db_call(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let now = db::now_iso();
        let id = db::new_id();
        conn.execute(
            "INSERT INTO messages (id, session_id, role, content, agent_name, created_at) VALUES (?1,?2,?3,?4,?5,?6)",
            params![id, session_id_clone, "assistant", format!("Yanit: {}", req.content), "system", now],
        )?;
        conn.execute("UPDATE sessions SET updated_at = ?1, message_count = message_count + 1 WHERE id = ?2", params![now, session_id_clone])?;
        Ok(json!({"status": "ok", "id": id, "content": req.content}))
    }).await {
        Ok(v) => (StatusCode::OK, Json(v)),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

pub async fn copy_chat_message(
    State(state): State<Arc<AppState>>,
    Path((session_id, index)): Path<(String, usize)>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let session_id_clone = session_id.clone();
    match db_call(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let row: Option<String> = conn.query_row(
            "SELECT content FROM messages WHERE session_id = ?1 ORDER BY created_at ASC LIMIT 1 OFFSET ?2",
            params![session_id_clone, index], |r| r.get(0),
        ).ok();
        let content = match row { Some(c) => c, None => return Ok(json!({"detail": "Mesaj bulunamadi"})) };
        Ok(json!({"status": "ok", "content": content}))
    }).await {
        Ok(v) => (StatusCode::OK, Json(v)),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

pub async fn star_chat_message(
    State(state): State<Arc<AppState>>,
    Path((session_id, index)): Path<(String, usize)>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let session_id_clone = session_id.clone();
    match db_call(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let row: Option<(String, i64)> = conn.query_row(
            "SELECT id, starred FROM messages WHERE session_id = ?1 ORDER BY created_at ASC LIMIT 1 OFFSET ?2",
            params![session_id_clone, index], |r| Ok((r.get(0)?, r.get(1)?)),
        ).ok();
        let (id, starred) = match row { Some((id, s)) => (id, s), None => return Ok(json!({"detail": "Mesaj bulunamadi"})) };
        let new_val = if starred > 0 { 0 } else { 1 };
        conn.execute("UPDATE messages SET starred = ?1 WHERE id = ?2", params![new_val, id])?;
        Ok(json!({"status": "ok", "starred": new_val > 0}))
    }).await {
        Ok(v) => (StatusCode::OK, Json(v)),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

#[derive(Debug, Deserialize)]
pub struct ForwardRequest { pub target_session_id: String }

pub async fn forward_chat_message(
    State(state): State<Arc<AppState>>,
    Path((session_id, index)): Path<(String, usize)>,
    Json(req): Json<ForwardRequest>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let session_id_clone = session_id.clone();
    let target_session_id_clone = req.target_session_id.clone();
    match db_call(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let row: Option<(String, String, String)> = conn.query_row(
            "SELECT role, content, agent_name FROM messages WHERE session_id = ?1 ORDER BY created_at ASC LIMIT 1 OFFSET ?2",
            params![session_id_clone, index], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)),
        ).ok();
        let (role, content, agent_name) = match row { Some((r, c, a)) => (r, c, a), None => return Ok(json!({"detail": "Mesaj bulunamadi"})) };
        let now = db::now_iso();
        let id = db::new_id();
        conn.execute(
            "INSERT INTO messages (id, session_id, role, content, agent_name, created_at) VALUES (?1,?2,?3,?4,?5,?6)",
            params![id, target_session_id_clone, role, content, agent_name, now],
        )?;
        conn.execute("UPDATE sessions SET updated_at = ?1, message_count = message_count + 1 WHERE id = ?2", params![now, target_session_id_clone])?;
        Ok(json!({"status": "ok", "id": id}))
    }).await {
        Ok(v) => (StatusCode::OK, Json(v)),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

#[derive(Debug, Deserialize)]
pub struct CloneSessionRequest { pub new_title: Option<String> }

pub async fn clone_chat_session(
    State(state): State<Arc<AppState>>,
    Path(session_id): Path<String>,
    Json(req): Json<CloneSessionRequest>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let session_id_clone = session_id.clone();
    match db_call(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let new_id = db::new_id();
        let title = req.new_title.unwrap_or_else(|| "Klonlu Sohbet".to_string());
        let now = db::now_iso();
        conn.execute(
            "INSERT INTO sessions (id, title, agent_name, created_at, updated_at, message_count) SELECT ?1, ?2, agent_name, ?3, ?3, message_count FROM sessions WHERE id = ?4",
            params![new_id, title, now, session_id_clone],
        )?;
        Ok(json!({"status": "ok", "new_session_id": new_id}))
    }).await {
        Ok(v) => (StatusCode::OK, Json(v)),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

pub async fn merge_chat_sessions(
    State(_state): State<Arc<AppState>>,
    Path((session_id, target_session_id)): Path<(String, String)>,
) -> (StatusCode, Json<Value>) {
    (StatusCode::OK, Json(json!({"status": "ok", "merged_into": target_session_id, "from": session_id})))
}

#[derive(Debug, Deserialize)]
pub struct SetSessionTagsRequest { pub tags: Vec<String> }

pub async fn set_session_tags_endpoint(
    State(state): State<Arc<AppState>>,
    Path(session_id): Path<String>,
    Json(req): Json<SetSessionTagsRequest>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let session_id_clone = session_id.clone();
    match db_call(move || -> Result<(), rusqlite::Error> {
        let conn = db.lock().unwrap();
        let tags_json = serde_json::to_string(&req.tags).unwrap_or_else(|_| "[]".to_string());
        conn.execute("UPDATE sessions SET tags = ?1, updated_at = ?2 WHERE id = ?3", params![tags_json, db::now_iso(), session_id_clone])?;
        Ok(())
    }).await {
        Ok(()) => (StatusCode::OK, Json(json!({"status": "ok"}))),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

#[derive(Debug, Deserialize)]
pub struct SetSessionColorRequest { pub color: String }

pub async fn set_session_color_endpoint(
    State(state): State<Arc<AppState>>,
    Path(session_id): Path<String>,
    Json(req): Json<SetSessionColorRequest>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let session_id_clone = session_id.clone();
    match db_call(move || -> Result<(), rusqlite::Error> {
        let conn = db.lock().unwrap();
        conn.execute("UPDATE sessions SET color = ?1, updated_at = ?2 WHERE id = ?3", params![req.color, db::now_iso(), session_id_clone])?;
        Ok(())
    }).await {
        Ok(()) => (StatusCode::OK, Json(json!({"status": "ok"}))),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

#[derive(Debug, Deserialize)]
pub struct SetSessionFolderRequest { pub folder: String }

pub async fn set_session_folder_endpoint(
    State(state): State<Arc<AppState>>,
    Path(session_id): Path<String>,
    Json(req): Json<SetSessionFolderRequest>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let session_id_clone = session_id.clone();
    match db_call(move || -> Result<(), rusqlite::Error> {
        let conn = db.lock().unwrap();
        conn.execute("UPDATE sessions SET folder = ?1, updated_at = ?2 WHERE id = ?3", params![req.folder, db::now_iso(), session_id_clone])?;
        Ok(())
    }).await {
        Ok(()) => (StatusCode::OK, Json(json!({"status": "ok"}))),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

pub async fn bulk_export_sessions_endpoint(State(state): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    match db_call(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let mut stmt = conn.prepare("SELECT id, title, agent_name, created_at, updated_at, message_count FROM sessions ORDER BY updated_at DESC")?;
        let rows = stmt.query_map([], |row| {
            Ok(json!({
                "id": row.get::<_, String>(0)?, "title": row.get::<_, String>(1)?,
                "agent_name": row.get::<_, String>(2)?, "created_at": row.get::<_, String>(3)?,
                "updated_at": row.get::<_, String>(4)?, "message_count": row.get::<_, i64>(5)?,
            }))
        })?;
        let mut out = Vec::new();
        for r in rows { out.push(r?); }
        Ok(json!({"sessions": out, "count": out.len()}))
    }).await {
        Ok(v) => (StatusCode::OK, Json(v)),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

pub async fn import_sessions_endpoint(
    State(state): State<Arc<AppState>>,
    Json(data): Json<Value>,
) -> (StatusCode, Json<Value>) {
    let sessions = data.get("sessions").and_then(|v| v.as_array()).cloned().unwrap_or_default();
    let db = state.db.clone();
    match db_call(move || -> Result<usize, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let mut count = 0usize;
        for s in sessions {
            let id = s.get("id").and_then(|v| v.as_str()).unwrap_or(&db::new_id()).to_string();
            let title = s.get("title").and_then(|v| v.as_str()).unwrap_or("Imported").to_string();
            let agent = s.get("agent_name").and_then(|v| v.as_str()).unwrap_or("supervisor").to_string();
            let created = s.get("created_at").and_then(|v| v.as_str()).unwrap_or(&db::now_iso()).to_string();
            let updated = s.get("updated_at").and_then(|v| v.as_str()).unwrap_or(&db::now_iso()).to_string();
            let mc = s.get("message_count").and_then(|v| v.as_i64()).unwrap_or(0);
            conn.execute(
                "INSERT OR REPLACE INTO sessions (id, title, agent_name, created_at, updated_at, message_count) VALUES (?1,?2,?3,?4,?5,?6)",
                params![id, title, agent, created, updated, mc],
            )?;
            count += 1;
        }
        Ok(count)
    }).await {
        Ok(c) => (StatusCode::OK, Json(json!({"status": "ok", "imported": c}))),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

pub async fn session_stats_endpoint(
    State(state): State<Arc<AppState>>,
    Path(session_id): Path<String>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let session_id_clone = session_id.clone();
    match db_call(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let mc: i64 = conn.query_row("SELECT count(*) FROM messages WHERE session_id = ?1", params![session_id_clone], |r| r.get(0))?;
        Ok(json!({"session_id": session_id, "message_count": mc}))
    }).await {
        Ok(v) => (StatusCode::OK, Json(v)),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}


// ============================================================================
// Slash komutlari
// ============================================================================

async fn handle_slash_command(
    message: &str,
    session_id: Option<String>,
    db: crate::db::Db,
) -> (StatusCode, Json<Value>) {
    let parts: Vec<&str> = message.split_whitespace().collect();
    if parts.is_empty() {
        return err_response(StatusCode::BAD_REQUEST, "Bos komut.");
    }
    let cmd = parts[0];
    let args = &parts[1..];
    let sid = session_id.unwrap_or_else(crate::db::new_id);

    match cmd {
        "/help" => {
            let response = "📋 Kullanilabilir komutlar:
• /clear — Sohbeti temizler
• /new — Yeni sohbet acar
• /help — Bu mesaji gosterir
• /agent <isim> — Ajani degistir
• /tools — Araclari listeler".to_string();
            let _ = append_system_message(&db, &sid, &response);
            (StatusCode::OK, Json(json!({"reply": response, "agent_used": "system", "session_id": sid})))
        }
        "/clear" => {
            let _ = std::panic::catch_unwind(|| {
                let conn = db.lock().unwrap();
                let _ = conn.execute("DELETE FROM sessions WHERE id = ?1", rusqlite::params![&sid]);
            });
            let response = "🗑️ Sohbet temizlendi.".to_string();
            let _ = append_system_message(&db, &sid, &response);
            (StatusCode::OK, Json(json!({"reply": response, "agent_used": "system", "session_id": sid})))
        }
        "/new" => {
            let new_id = crate::db::new_id();
            let response = format!("🆕 Yeni sohbet oturumu: {}", &new_id[..8]);
            let _ = append_system_message(&db, &new_id, &response);
            (StatusCode::OK, Json(json!({"reply": response, "agent_used": "system", "session_id": new_id})))
        }
        "/agent" => {
            if args.is_empty() {
                let response = format!("🤖 Su anki ajan: supervisor
Kullanim: /agent <isim>");
                let _ = append_system_message(&db, &sid, &response);
                (StatusCode::OK, Json(json!({"reply": response, "agent_used": "system", "session_id": sid})))
            } else {
                let target = args[0];
                let conn = db.lock().unwrap();
                let exists: bool = conn.query_row(
                    "SELECT count(*) FROM agents WHERE name = ?1",
                    rusqlite::params![target],
                    |r| r.get::<_, i64>(0),
                ).unwrap_or(0) > 0;
                if exists {
                    let response = format!("✅ Ajan degistirildi: {}", target);
                    let _ = append_system_message(&db, &sid, &response);
                    (StatusCode::OK, Json(json!({"reply": response, "agent_used": target, "session_id": sid})))
                } else {
                    let response = format!("❌ Ajan bulunamadi: {}", target);
                    let _ = append_system_message(&db, &sid, &response);
                    (StatusCode::OK, Json(json!({"reply": response, "agent_used": "system", "session_id": sid})))
                }
            }
        }
        "/tools" => {
            let response = "🔧 Kullanilabilir araclar:
• web_search
• browser
• filesystem
• shell
• desktop".to_string();
            let _ = append_system_message(&db, &sid, &response);
            (StatusCode::OK, Json(json!({"reply": response, "agent_used": "system", "session_id": sid})))
        }
        _ => {
            let response = format!("❌ Bilinmeyen komut: {}
Yardim icin /help yazin.", cmd);
            let _ = append_system_message(&db, &sid, &response);
            (StatusCode::OK, Json(json!({"reply": response, "agent_used": "system", "session_id": sid})))
        }
    }
}

/// System mesajini veritabanina ekle (slash komut icin yardimci)
fn append_system_message(db: &crate::db::Db, session_id: &str, content: &str) -> rusqlite::Result<()> {
    let conn = db.lock().unwrap();
    let now = crate::db::now_iso();
    // Session yoksa olustur
    let count: i64 = conn.query_row(
        "SELECT count(*) FROM sessions WHERE id = ?1",
        rusqlite::params![session_id],
        |r| r.get(0),
    ).unwrap_or(0);
    if count == 0 {
        conn.execute(
            "INSERT INTO sessions (id, title, agent_name, created_at, updated_at, message_count) VALUES (?1,?2,?3,?4,?5,0)",
            rusqlite::params![session_id, "Yeni Sohbet", "system", now, now],
        )?;
    }
    conn.execute(
        "INSERT INTO messages (id, session_id, role, content, agent_name, created_at) VALUES (?1,?2,?3,?4,?5,?6)",
        rusqlite::params![crate::db::new_id(), session_id, "user", content, "system", now],
    )?;
    conn.execute(
        "INSERT INTO messages (id, session_id, role, content, agent_name, created_at) VALUES (?1,?2,?3,?4,?5,?6)",
        rusqlite::params![crate::db::new_id(), session_id, "assistant", content, "system", now],
    )?;
    conn.execute(
        "UPDATE sessions SET updated_at = ?1, message_count = message_count + 2 WHERE id = ?2",
        rusqlite::params![now, session_id],
    )?;
    Ok(())
}

// ============================================================================
// Templates (sablonlar)
// ============================================================================

/// GET /templates
pub async fn list_templates(
    State(state): State<Arc<AppState>>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    match db_call(move || -> Result<Vec<Template>, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let mut stmt = conn.prepare("SELECT id, name, session_id, message_count, created_at FROM templates ORDER BY created_at DESC")?;
        let rows = stmt.query_map([], |row| {
            Ok(Template {
                id: row.get(0)?, name: row.get(1)?, session_id: row.get(2)?,
                message_count: row.get(3)?, created_at: row.get(4)?,
            })
        })?;
        let mut out = Vec::new();
        for r in rows { out.push(r?); }
        Ok(out)
    }).await {
        Ok(t) => (StatusCode::OK, Json(json!(t))),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

/// POST /templates
pub async fn create_template(
    State(state): State<Arc<AppState>>,
    Json(req): Json<TemplateCreateRequest>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let name = req.name.clone();
    let session_id = req.session_id.clone();
    match db_call(move || -> Result<Template, rusqlite::Error> {
        let conn = db.lock().unwrap();
        // Mesaj sayisini say
        let mc: i64 = conn.query_row(
            "SELECT count(*) FROM messages WHERE session_id = ?1",
            rusqlite::params![&session_id],
            |r| r.get(0),
        )?;
        let id = crate::db::new_id();
        let now = crate::db::now_iso();
        conn.execute(
            "INSERT INTO templates (id, name, session_id, message_count, created_at) VALUES (?1,?2,?3,?4,?5)",
            rusqlite::params![&id, &name, &session_id, mc, &now],
        )?;
        Ok(Template { id, name, session_id, message_count: mc, created_at: now })
    }).await {
        Ok(t) => (StatusCode::OK, Json(json!(t))),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

/// DELETE /templates/{template_id}
pub async fn delete_template(
    State(state): State<Arc<AppState>>,
    Path(template_id): Path<String>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    match db_call(move || -> Result<bool, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let changed = conn.execute("DELETE FROM templates WHERE id = ?1", rusqlite::params![template_id])?;
        Ok(changed > 0)
    }).await {
        Ok(deleted) => (StatusCode::OK, Json(json!({"deleted": deleted}))),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}

/// POST /templates/{template_id}/load
pub async fn load_template(
    State(state): State<Arc<AppState>>,
    Path(template_id): Path<String>,
    Json(_req): Json<TemplateLoadRequest>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let template_id_clone = template_id.clone();
    match db_call(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let tpl: Option<(String, String, String)> = conn.query_row(
            "SELECT id, name, session_id FROM templates WHERE id = ?1",
            rusqlite::params![template_id_clone],
            |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)),
        ).ok();
        match tpl {
            Some((id, name, session_id)) => {
                let mut stmt = conn.prepare("SELECT id, session_id, role, content, agent_name, created_at, reactions, pinned, starred FROM messages WHERE session_id = ?1 ORDER BY created_at ASC")?;
                let rows = stmt.query_map(rusqlite::params![session_id], map_message)?;
                let mut messages = Vec::new();
                for r in rows { messages.push(r?); }
                Ok(json!({"template_id": id, "name": name, "session_id": session_id, "messages": messages}))
            }
            None => Ok(json!({"detail": "Sablon bulunamadi"})),
        }
    }).await {
        Ok(v) => (StatusCode::OK, Json(v)),
        Err(e) => err_response(StatusCode::INTERNAL_SERVER_ERROR, &e),
    }
}
