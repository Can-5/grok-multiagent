//! Proje route'lari: /projects/*

use axum::{
    extract::{State, Json, Path},
    http::StatusCode,
};
use serde_json::{json, Value};
use std::sync::Arc;
use rusqlite::params;

use crate::{db, models::ProjectCreateRequest, state::AppState};

fn err(status: StatusCode, detail: &str) -> (StatusCode, Json<Value>) {
    (status, Json(json!({"detail": detail})))
}

pub async fn proj_create(
    State(state): State<Arc<AppState>>,
    Json(req): Json<ProjectCreateRequest>,
) -> (StatusCode, Json<Value>) {
    if req.name.trim().is_empty() {
        return err(StatusCode::BAD_REQUEST, "Proje adi gerekli.");
    }
    let db = state.db.clone();
    let name_clone = req.name.clone();
    let desc_clone = req.description.clone();
    match tokio::task::spawn_blocking(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let id = db::new_id();
        let now = db::now_iso();
        conn.execute("INSERT INTO projects (id, name, description, created_at, updated_at) VALUES (?1,?2,?3,?4,?5)", params![id, req.name, req.description, now, now])?;
        Ok(json!({"id": id, "name": name_clone, "description": desc_clone, "created_at": now}))
    }).await {
        Ok(Ok(v)) => (StatusCode::OK, Json(v)),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub async fn proj_list(State(state): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    match tokio::task::spawn_blocking(move || -> Result<Vec<Value>, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let mut stmt = conn.prepare("SELECT id, name, description, created_at, updated_at FROM projects ORDER BY name")?;
        let rows = stmt.query_map([], |r| Ok(json!({"id": r.get::<_, String>(0)?, "name": r.get::<_, String>(1)?, "description": r.get::<_, String>(2)?, "created_at": r.get::<_, String>(3)?, "updated_at": r.get::<_, String>(4)?})))?;
        let mut out = Vec::new();
        for r in rows { out.push(r?); }
        Ok(out)
    }).await {
        Ok(Ok(v)) => (StatusCode::OK, Json(json!(v))),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub async fn proj_stats(State(state): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    match tokio::task::spawn_blocking(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let count: i64 = conn.query_row("SELECT count(*) FROM projects", [], |r| r.get(0))?;
        Ok(json!({"projects": count}))
    }).await {
        Ok(Ok(v)) => (StatusCode::OK, Json(v)),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}
