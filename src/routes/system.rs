//! Sistem route'lari: /system/*

use axum::{
    extract::{State, Query},
    http::StatusCode,
    Json,
};
use serde_json::{json, Value};
use std::sync::Arc;
use std::time::Instant;
use std::collections::HashMap;
use rusqlite::params;

use crate::{db, state::AppState};

static START_TIME: std::sync::OnceLock<Instant> = std::sync::OnceLock::new();

pub async fn system_version(State(_state): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    (StatusCode::OK, Json(json!({"version": env!("CARGO_PKG_VERSION"), "name": "grok-multiagent", "runtime": "rust"})))
}

pub async fn system_uptime(State(_state): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    let start = START_TIME.get_or_init(Instant::now);
    let secs = start.elapsed().as_secs();
    (StatusCode::OK, Json(json!({"uptime_seconds": secs, "uptime": format!("{}s", secs)})))
}

pub async fn system_backup(State(state): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    match tokio::task::spawn_blocking(move || -> Result<String, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let backup_path = std::env::temp_dir().join(format!("grok_backup_{}.db", db::new_id()));
        let mut dest = rusqlite::Connection::open(&backup_path)?;
        {
            let mut backup = rusqlite::backup::Backup::new(&conn, &mut dest)?;
            backup.step(-1)?;
        }
        Ok(backup_path.to_string_lossy().to_string())
    }).await {
        Ok(Ok(p)) => (StatusCode::OK, Json(json!({"status": "ok", "backup_path": p}))),
        Ok(Err(e)) => (StatusCode::INTERNAL_SERVER_ERROR, Json(json!({"detail": format!("{e}")}))),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(json!({"detail": format!("{e}")}))),
    }
}

pub async fn system_restore(
    State(_state): State<Arc<AppState>>,
    Json(_req): Json<crate::models::SystemRestoreRequest>,
) -> (StatusCode, Json<Value>) {
    (StatusCode::OK, Json(json!({"status": "ok", "message": "Restore mock"})))
}

pub async fn system_clear_all(State(state): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    match tokio::task::spawn_blocking(move || -> Result<usize, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let n = conn.execute("DELETE FROM messages", [])?;
        Ok(n)
    }).await {
        Ok(Ok(n)) => (StatusCode::OK, Json(json!({"status": "ok", "deleted_messages": n}))),
        Ok(Err(e)) => (StatusCode::INTERNAL_SERVER_ERROR, Json(json!({"detail": format!("{e}")}))),
        Err(e) => (StatusCode::INTERNAL_SERVER_ERROR, Json(json!({"detail": format!("{e}")}))),
    }
}

pub async fn system_config_export(State(_state): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    (StatusCode::OK, Json(json!({"config": {"theme": "system", "language": "tr", "version": env!("CARGO_PKG_VERSION")}})))
}

pub async fn system_config_import(
    State(_state): State<Arc<AppState>>,
    Json(_req): Json<crate::models::SystemConfigImportRequest>,
) -> (StatusCode, Json<Value>) {
    (StatusCode::OK, Json(json!({"status": "ok", "message": "Config imported (mock)"})))
}

pub async fn system_logs(
    State(_state): State<Arc<AppState>>,
    Query(params): Query<HashMap<String, String>>,
) -> (StatusCode, Json<Value>) {
    let _ = params;
    let lines: usize = 50;
    let mut logs: Vec<Value> = Vec::new();
    for i in 0..lines {
        logs.push(json!({"line": i + 1, "level": "info", "message": format!("Log entry {}", i + 1), "time": db::now_iso()}));
    }
    (StatusCode::OK, Json(json!({"logs": logs, "count": lines})))
}

pub async fn system_error_report(
    State(_state): State<Arc<AppState>>,
    Json(_report): Json<Value>,
) -> (StatusCode, Json<Value>) {
    (StatusCode::OK, Json(json!({"status": "ok", "reported": true})))
}

pub async fn system_feature_flags(State(_state): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    (StatusCode::OK, Json(json!({"rust_backend": true, "ws_sync": false, "pdf_export": false, "voice": false})))
}
