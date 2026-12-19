//! Veri tablosu route'lari: /data-table/*

use axum::{
    extract::{State, Json, Path, Query},
    http::StatusCode,
};
use serde_json::{json, Value};
use std::sync::Arc;
use rusqlite::params;
use std::collections::HashMap;

use crate::{db, models::DataTableCreateRequest, state::AppState};

fn err(status: StatusCode, detail: &str) -> (StatusCode, Json<Value>) {
    (status, Json(json!({"detail": detail})))
}

pub async fn dt_create_table(
    State(state): State<Arc<AppState>>,
    Json(req): Json<DataTableCreateRequest>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    match tokio::task::spawn_blocking(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let id = db::new_id();
        let now = db::now_iso();
        let cols_json = serde_json::to_string(&req.columns).unwrap_or_else(|_| "[]".to_string());
        conn.execute("INSERT INTO data_tables (id, name, columns, created_at, updated_at) VALUES (?1,?2,?3,?4,?5)", params![id, req.name, cols_json, now, now])?;
        Ok(json!({"id": id, "name": req.name, "columns": req.columns, "created_at": now}))
    }).await {
        Ok(Ok(v)) => (StatusCode::OK, Json(v)),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub async fn dt_list_tables(State(state): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    match tokio::task::spawn_blocking(move || -> Result<Vec<Value>, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let mut stmt = conn.prepare("SELECT id, name, columns, created_at, updated_at FROM data_tables ORDER BY name")?;
        let rows = stmt.query_map([], |r| {
            let cols: String = r.get(2)?;
            Ok(json!({"id": r.get::<_, String>(0)?, "name": r.get::<_, String>(1)?, "columns": serde_json::from_str(&cols).unwrap_or(json!([])), "created_at": r.get::<_, String>(3)?, "updated_at": r.get::<_, String>(4)?}))
        })?;
        let mut out = Vec::new();
        for r in rows { out.push(r?); }
        Ok(out)
    }).await {
        Ok(Ok(v)) => (StatusCode::OK, Json(json!(v))),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub async fn dt_get_table(
    State(state): State<Arc<AppState>>,
    Path(table_id): Path<String>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    match tokio::task::spawn_blocking(move || -> Result<Option<Value>, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let row = conn.query_row(
            "SELECT id, name, columns, created_at, updated_at FROM data_tables WHERE id = ?1",
            params![table_id],
            |r| {
                let cols: String = r.get(2)?;
                Ok(json!({"id": r.get::<_, String>(0)?, "name": r.get::<_, String>(1)?, "columns": serde_json::from_str(&cols).unwrap_or(json!([])), "created_at": r.get::<_, String>(3)?, "updated_at": r.get::<_, String>(4)?}))
            },
        ).ok();
        Ok(row)
    }).await {
        Ok(Ok(Some(v))) => (StatusCode::OK, Json(v)),
        Ok(Ok(None)) => (StatusCode::NOT_FOUND, Json(json!({"detail": "Tablo bulunamadi"}))),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub async fn dt_add_row(
    State(state): State<Arc<AppState>>,
    Path(table_id): Path<String>,
    Json(payload): Json<Value>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    match tokio::task::spawn_blocking(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let id = db::new_id();
        let data_json = serde_json::to_string(&payload).unwrap_or_else(|_| "{}".to_string());
        conn.execute("INSERT INTO data_table_rows (id, table_id, data, created_at) VALUES (?1,?2,?3,?4)", params![id, table_id, data_json, db::now_iso()])?;
        Ok(json!({"id": id, "table_id": table_id, "status": "added"}))
    }).await {
        Ok(Ok(v)) => (StatusCode::OK, Json(v)),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub async fn dt_add_rows_bulk(
    State(state): State<Arc<AppState>>,
    Path(table_id): Path<String>,
    Json(payload): Json<Value>,
) -> (StatusCode, Json<Value>) {
    let rows = payload.get("rows").and_then(|v| v.as_array()).cloned().unwrap_or_default();
    let db = state.db.clone();
    match tokio::task::spawn_blocking(move || -> Result<usize, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let mut count = 0usize;
        for r in rows {
            let id = db::new_id();
            let data_json = serde_json::to_string(&r).unwrap_or_else(|_| "{}".to_string());
            conn.execute("INSERT INTO data_table_rows (id, table_id, data, created_at) VALUES (?1,?2,?3,?4)", params![id, table_id, data_json, db::now_iso()])?;
            count += 1;
        }
        Ok(count)
    }).await {
        Ok(Ok(c)) => (StatusCode::OK, Json(json!({"status": "ok", "added": c}))),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub async fn dt_query_table(
    State(state): State<Arc<AppState>>,
    Path(table_id): Path<String>,
    Query(_params): Query<HashMap<String, String>>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    match tokio::task::spawn_blocking(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let mut stmt = conn.prepare("SELECT id, data, created_at FROM data_table_rows WHERE table_id = ?1 ORDER BY created_at DESC LIMIT 100")?;
        let rows = stmt.query_map(params![table_id], |r| {
            let data: String = r.get(1)?;
            Ok(json!({"id": r.get::<_, String>(0)?, "data": serde_json::from_str(&data).unwrap_or(Value::Object(Default::default())), "created_at": r.get::<_, String>(2)?}))
        })?;
        let mut out = Vec::new();
        for r in rows { out.push(r?); }
        Ok(json!({"table_id": table_id, "rows": out, "count": out.len()}))
    }).await {
        Ok(Ok(v)) => (StatusCode::OK, Json(v)),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub async fn dt_update_row(
    State(state): State<Arc<AppState>>,
    Path((table_id, row_id)): Path<(String, String)>,
    Json(payload): Json<Value>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    match tokio::task::spawn_blocking(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let data_json = serde_json::to_string(&payload).unwrap_or_else(|_| "{}".to_string());
        conn.execute("UPDATE data_table_rows SET data = ?1 WHERE id = ?2 AND table_id = ?3", params![data_json, row_id, table_id])?;
        Ok(json!({"id": row_id, "status": "updated"}))
    }).await {
        Ok(Ok(v)) => (StatusCode::OK, Json(v)),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub async fn dt_delete_row(
    State(state): State<Arc<AppState>>,
    Path((table_id, row_id)): Path<(String, String)>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    match tokio::task::spawn_blocking(move || -> Result<bool, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let changed = conn.execute("DELETE FROM data_table_rows WHERE id = ?1 AND table_id = ?2", params![row_id, table_id])?;
        Ok(changed > 0)
    }).await {
        Ok(Ok(deleted)) => (StatusCode::OK, Json(json!({"deleted": deleted}))),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub async fn dt_export_csv(
    State(state): State<Arc<AppState>>,
    Path(table_id): Path<String>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let table_id_clone = table_id.clone();
    match tokio::task::spawn_blocking(move || -> Result<String, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let mut stmt = conn.prepare("SELECT data FROM data_table_rows WHERE table_id = ?1 ORDER BY created_at DESC")?;
        let rows = stmt.query_map(params![table_id_clone], |r| r.get::<_, String>(0))?;
        let mut csv = String::new();
        let mut first = true;
        for r in rows {
            let data: Value = serde_json::from_str(&r?).unwrap_or(Value::Object(Default::default()));
            if first {
                if let Value::Object(map) = &data {
                    for (k, _) in map { csv.push_str(k); csv.push(','); }
                    csv.push_str("\n");
                    first = false;
                }
            }
            if let Value::Object(map) = &data {
                for (_, v) in map { csv.push_str(&v.to_string()); csv.push(','); }
                csv.push_str("\n");
            }
        }
        Ok(csv)
    }).await {
        Ok(Ok(csv)) => (StatusCode::OK, Json(json!({"table_id": table_id, "csv": csv}))),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub async fn dt_import_csv(
    State(state): State<Arc<AppState>>,
    Path(table_id): Path<String>,
    Json(payload): Json<Value>,
) -> (StatusCode, Json<Value>) {
    let csv = payload.get("csv").and_then(|v| v.as_str()).unwrap_or("").to_string();
    let db = state.db.clone();
    match tokio::task::spawn_blocking(move || -> Result<usize, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let mut count = 0usize;
        for line in csv.lines().skip(1) {
            if line.trim().is_empty() { continue; }
            let id = db::new_id();
            let fields: Vec<&str> = line.split(',').collect();
            let mut map = serde_json::Map::new();
            for (i, f) in fields.iter().enumerate() {
                map.insert(format!("col{}", i), Value::String(f.to_string()));
            }
            conn.execute(
                "INSERT INTO data_table_rows (id, table_id, data, created_at) VALUES (?1,?2,?3,?4)",
                params![id, table_id, serde_json::to_string(&Value::Object(map)).unwrap(), db::now_iso()],
            )?;
            count += 1;
        }
        Ok(count)
    }).await {
        Ok(Ok(c)) => (StatusCode::OK, Json(json!({"status": "ok", "imported": c}))),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub async fn dt_delete_table(
    State(state): State<Arc<AppState>>,
    Path(table_id): Path<String>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    match tokio::task::spawn_blocking(move || -> Result<bool, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let changed = conn.execute("DELETE FROM data_tables WHERE id = ?1", params![table_id])?;
        Ok(changed > 0)
    }).await {
        Ok(Ok(deleted)) => (StatusCode::OK, Json(json!({"deleted": deleted}))),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub async fn dt_stats(State(state): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    match tokio::task::spawn_blocking(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let tables: i64 = conn.query_row("SELECT count(*) FROM data_tables", [], |r| r.get(0))?;
        let rows: i64 = conn.query_row("SELECT count(*) FROM data_table_rows", [], |r| r.get(0))?;
        Ok(json!({"tables": tables, "rows": rows}))
    }).await {
        Ok(Ok(v)) => (StatusCode::OK, Json(v)),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}
