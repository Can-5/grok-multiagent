//! Bilgi havuzu route'lari: /kb/*

use axum::{
    extract::{State, Json, Query, Path},
    http::StatusCode,
};
use serde_json::{json, Value};
use std::sync::Arc;
use rusqlite::params;
use std::collections::HashMap;

use crate::{db, state::AppState};

fn err(status: StatusCode, detail: &str) -> (StatusCode, Json<Value>) {
    (status, Json(json!({"detail": detail})))
}

pub async fn kb_create_category(
    State(state): State<Arc<AppState>>,
    Json(payload): Json<Value>,
) -> (StatusCode, Json<Value>) {
    let name = payload.get("name").and_then(|v| v.as_str()).unwrap_or("").to_string();
    if name.trim().is_empty() {
        return err(StatusCode::BAD_REQUEST, "Kategori adi gerekli.");
    }
    let db = state.db.clone();
    match tokio::task::spawn_blocking(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let id = db::new_id();
        let now = db::now_iso();
        let desc = payload.get("description").and_then(|v| v.as_str()).unwrap_or("").to_string();
        conn.execute("INSERT INTO kb_categories (id, name, description, created_at) VALUES (?1,?2,?3,?4)", params![id, name, desc, now])?;
        Ok(json!({"id": id, "name": name, "description": desc, "created_at": now}))
    }).await {
        Ok(Ok(v)) => (StatusCode::OK, Json(v)),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub async fn kb_list_categories(State(state): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    match tokio::task::spawn_blocking(move || -> Result<Vec<Value>, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let mut stmt = conn.prepare("SELECT id, name, description, created_at FROM kb_categories ORDER BY name")?;
        let rows = stmt.query_map([], |r| Ok(json!({"id": r.get::<_, String>(0)?, "name": r.get::<_, String>(1)?, "description": r.get::<_, String>(2)?, "created_at": r.get::<_, String>(3)?})))?;
        let mut out = Vec::new();
        for r in rows { out.push(r?); }
        Ok(out)
    }).await {
        Ok(Ok(v)) => (StatusCode::OK, Json(json!(v))),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub async fn kb_create_tag(
    State(state): State<Arc<AppState>>,
    Json(payload): Json<Value>,
) -> (StatusCode, Json<Value>) {
    let name = payload.get("name").and_then(|v| v.as_str()).unwrap_or("").to_string();
    if name.trim().is_empty() {
        return err(StatusCode::BAD_REQUEST, "Etiket adi gerekli.");
    }
    let db = state.db.clone();
    match tokio::task::spawn_blocking(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let id = db::new_id();
        conn.execute("INSERT INTO kb_tags (id, name, created_at) VALUES (?1,?2,?3)", params![id, name, db::now_iso()])?;
        Ok(json!({"id": id, "name": name, "created_at": db::now_iso()}))
    }).await {
        Ok(Ok(v)) => (StatusCode::OK, Json(v)),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub async fn kb_list_tags(State(state): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    match tokio::task::spawn_blocking(move || -> Result<Vec<Value>, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let mut stmt = conn.prepare("SELECT id, name, created_at FROM kb_tags ORDER BY name")?;
        let rows = stmt.query_map([], |r| Ok(json!({"id": r.get::<_, String>(0)?, "name": r.get::<_, String>(1)?, "created_at": r.get::<_, String>(2)?})))?;
        let mut out = Vec::new();
        for r in rows { out.push(r?); }
        Ok(out)
    }).await {
        Ok(Ok(v)) => (StatusCode::OK, Json(json!(v))),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub async fn kb_add_item(
    State(state): State<Arc<AppState>>,
    Json(req): Json<crate::models::KBItemRequest>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    match tokio::task::spawn_blocking(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let id = db::new_id();
        let now = db::now_iso();
        let tags_json = serde_json::to_string(&req.tags).unwrap_or_else(|_| "[]".to_string());
        conn.execute(
            "INSERT INTO kb_items (id, category_id, title, content, rating, rating_count, tags, created_at, updated_at) VALUES (?1,?2,?3,?4,?5,?6,?7,?8,?9)",
            params![id, req.category_id, req.title, req.content, 0, 0, tags_json, now, now],
        )?;
        Ok(json!({"id": id, "title": req.title, "created_at": now}))
    }).await {
        Ok(Ok(v)) => (StatusCode::OK, Json(v)),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub async fn kb_list_items(
    State(state): State<Arc<AppState>>,
    Query(params): Query<HashMap<String, String>>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let category_id = params.get("category_id").cloned();
    match tokio::task::spawn_blocking(move || -> Result<Vec<Value>, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let (sql, has_filter) = match &category_id {
            Some(_) => (
                "SELECT id, category_id, title, content, rating, rating_count, tags, created_at, updated_at FROM kb_items WHERE category_id = ?1 ORDER BY created_at DESC".to_string(),
                true,
            ),
            None => (
                "SELECT id, category_id, title, content, rating, rating_count, tags, created_at, updated_at FROM kb_items ORDER BY created_at DESC".to_string(),
                false,
            ),
        };
        let mut stmt = conn.prepare(&sql)?;
        let rows = if has_filter {
            stmt.query_map(params![category_id.unwrap()], map_kb_item)?
        } else {
            stmt.query_map([], map_kb_item)?
        };
        let mut out = Vec::new();
        for r in rows { out.push(r?); }
        Ok(out)
    }).await {
        Ok(Ok(v)) => (StatusCode::OK, Json(json!(v))),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

fn map_kb_item(row: &rusqlite::Row) -> rusqlite::Result<Value> {
    let tags: Option<String> = row.get(6).ok();
    Ok(json!({
        "id": row.get::<_, String>(0)?,
        "category_id": row.get::<_, Option<String>>(1)?,
        "title": row.get::<_, String>(2)?,
        "content": row.get::<_, String>(3)?,
        "rating": row.get::<_, i64>(4)?,
        "rating_count": row.get::<_, i64>(5)?,
        "tags": tags.and_then(|s| serde_json::from_str(&s).ok()).unwrap_or(json!([])),
        "created_at": row.get::<_, String>(7)?,
        "updated_at": row.get::<_, String>(8)?,
    }))
}

pub async fn kb_get_item(
    State(state): State<Arc<AppState>>,
    Path(item_id): Path<String>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    match tokio::task::spawn_blocking(move || -> Result<Option<Value>, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let row = conn.query_row(
            "SELECT id, category_id, title, content, rating, rating_count, tags, created_at, updated_at FROM kb_items WHERE id = ?1",
            params![item_id], map_kb_item,
        ).ok();
        Ok(row)
    }).await {
        Ok(Ok(Some(v))) => (StatusCode::OK, Json(v)),
        Ok(Ok(None)) => (StatusCode::NOT_FOUND, Json(json!({"detail": "Oge bulunamadi"}))),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub async fn kb_update_item(
    State(state): State<Arc<AppState>>,
    Path(item_id): Path<String>,
    Json(payload): Json<Value>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let title = payload.get("title").and_then(|v| v.as_str()).unwrap_or("").to_string();
    let content = payload.get("content").and_then(|v| v.as_str()).unwrap_or("").to_string();
    match tokio::task::spawn_blocking(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let now = db::now_iso();
        conn.execute("UPDATE kb_items SET title = ?1, content = ?2, updated_at = ?3 WHERE id = ?4", params![title, content, now, item_id])?;
        Ok(json!({"id": item_id, "status": "updated", "updated_at": now}))
    }).await {
        Ok(Ok(v)) => (StatusCode::OK, Json(v)),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub async fn kb_delete_item(
    State(state): State<Arc<AppState>>,
    Path(item_id): Path<String>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    match tokio::task::spawn_blocking(move || -> Result<bool, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let changed = conn.execute("DELETE FROM kb_items WHERE id = ?1", params![item_id])?;
        Ok(changed > 0)
    }).await {
        Ok(Ok(deleted)) => (StatusCode::OK, Json(json!({"deleted": deleted}))),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub async fn kb_search(
    State(state): State<Arc<AppState>>,
    Json(req): Json<crate::models::KBSearchRequest>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let q = req.q;
    match tokio::task::spawn_blocking(move || -> Result<Vec<Value>, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let like = format!("%{}%", q);
        let mut stmt = conn.prepare(
            "SELECT id, category_id, title, content, rating, rating_count, tags, created_at, updated_at FROM kb_items WHERE title LIKE ?1 OR content LIKE ?1 ORDER BY created_at DESC LIMIT 50",
        )?;
        let rows = stmt.query_map(params![like], map_kb_item)?;
        let mut out = Vec::new();
        for r in rows { out.push(r?); }
        Ok(out)
    }).await {
        Ok(Ok(v)) => (StatusCode::OK, Json(json!(v))),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub async fn kb_rate_item(
    State(state): State<Arc<AppState>>,
    Path(item_id): Path<String>,
    Json(payload): Json<Value>,
) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    let rating: i64 = payload.get("rating").and_then(|v| v.as_i64()).unwrap_or(0);
    match tokio::task::spawn_blocking(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        conn.execute("UPDATE kb_items SET rating = ?1, rating_count = rating_count + 1 WHERE id = ?2", params![rating, item_id])?;
        Ok(json!({"id": item_id, "rating": rating, "status": "rated"}))
    }).await {
        Ok(Ok(v)) => (StatusCode::OK, Json(v)),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}

pub async fn kb_stats(State(state): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    let db = state.db.clone();
    match tokio::task::spawn_blocking(move || -> Result<Value, rusqlite::Error> {
        let conn = db.lock().unwrap();
        let items: i64 = conn.query_row("SELECT count(*) FROM kb_items", [], |r| r.get(0))?;
        let cats: i64 = conn.query_row("SELECT count(*) FROM kb_categories", [], |r| r.get(0))?;
        let tags: i64 = conn.query_row("SELECT count(*) FROM kb_tags", [], |r| r.get(0))?;
        Ok(json!({"items": items, "categories": cats, "tags": tags}))
    }).await {
        Ok(Ok(v)) => (StatusCode::OK, Json(v)),
        Ok(Err(e)) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
        Err(e) => err(StatusCode::INTERNAL_SERVER_ERROR, &format!("{e}")),
    }
}
