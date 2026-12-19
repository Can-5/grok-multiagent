//! Sanal bilgisayar route'lari: /virtual-computer/* (mock)

use axum::{
    extract::{State, Json, Path},
    http::StatusCode,
    Json as AxumJson,
};
use serde_json::{json, Value};
use std::collections::HashMap;
use std::sync::Arc;

use crate::{db, state::AppState};

lazy_static::lazy_static! {
    static ref VC_SESSIONS: std::sync::Mutex<HashMap<String, VcSession>> = std::sync::Mutex::new(HashMap::new());
}

#[derive(Clone, Debug)]
struct VcSession {
    id: String,
    name: String,
    url: String,
    running: bool,
    created_at: String,
    content: String,
}

pub async fn vc_create(
    State(_state): State<Arc<AppState>>,
    AxumJson(req): AxumJson<crate::models::VirtualComputerCreateRequest>,
) -> (StatusCode, AxumJson<Value>) {
    let id = db::new_id();
    let now = db::now_iso();
    let name_clone = req.name.clone();
    VC_SESSIONS.lock().unwrap().insert(id.clone(), VcSession { id: id.clone(), name: req.name, url: "about:blank".into(), running: false, created_at: now, content: String::new() });
    (StatusCode::OK, AxumJson(json!({"computer_id": id, "name": name_clone, "status": "created", "running": false})))
}

pub async fn vc_list(State(_state): State<Arc<AppState>>) -> (StatusCode, AxumJson<Value>) {
    let list: Vec<Value> = VC_SESSIONS.lock().unwrap().values().map(|s| json!({"computer_id": s.id, "name": s.name, "url": s.url, "running": s.running, "created_at": s.created_at})).collect();
    (StatusCode::OK, AxumJson(json!(list)))
}

pub async fn vc_start(State(_state): State<Arc<AppState>>, Path(computer_id): Path<String>) -> (StatusCode, AxumJson<Value>) {
    if let Some(s) = VC_SESSIONS.lock().unwrap().get_mut(&computer_id) {
        s.running = true;
        (StatusCode::OK, AxumJson(json!({"computer_id": computer_id, "status": "started", "running": true})))
    } else {
        (StatusCode::NOT_FOUND, AxumJson(json!({"detail": "Bilgisayar bulunamadi"})))
    }
}

pub async fn vc_stop(State(_state): State<Arc<AppState>>, Path(computer_id): Path<String>) -> (StatusCode, AxumJson<Value>) {
    if let Some(s) = VC_SESSIONS.lock().unwrap().get_mut(&computer_id) {
        s.running = false;
        (StatusCode::OK, AxumJson(json!({"computer_id": computer_id, "status": "stopped", "running": false})))
    } else {
        (StatusCode::NOT_FOUND, AxumJson(json!({"detail": "Bilgisayar bulunamadi"})))
    }
}

pub async fn vc_delete(State(_state): State<Arc<AppState>>, Path(computer_id): Path<String>) -> (StatusCode, AxumJson<Value>) {
    let removed = VC_SESSIONS.lock().unwrap().remove(&computer_id).is_some();
    (StatusCode::OK, AxumJson(json!({"deleted": removed})))
}

pub async fn vc_screen(State(_state): State<Arc<AppState>>, Path(computer_id): Path<String>) -> (StatusCode, AxumJson<Value>) {
    if VC_SESSIONS.lock().unwrap().contains_key(&computer_id) {
        (StatusCode::OK, AxumJson(json!({"computer_id": computer_id, "screen": "mock-screen-base64", "status": "ok"})))
    } else {
        (StatusCode::NOT_FOUND, AxumJson(json!({"detail": "Bilgisayar bulunamadi"})))
    }
}

pub async fn vc_content(State(_state): State<Arc<AppState>>, Path(computer_id): Path<String>) -> (StatusCode, AxumJson<Value>) {
    if let Some(s) = VC_SESSIONS.lock().unwrap().get(&computer_id) {
        (StatusCode::OK, AxumJson(json!({"computer_id": computer_id, "content": s.content, "url": s.url, "status": "ok"})))
    } else {
        (StatusCode::NOT_FOUND, AxumJson(json!({"detail": "Bilgisayar bulunamadi"})))
    }
}

pub async fn vc_goto(
    State(_state): State<Arc<AppState>>,
    Path(computer_id): Path<String>,
    AxumJson(req): AxumJson<crate::models::VirtualComputerGotoRequest>,
) -> (StatusCode, AxumJson<Value>) {
    if let Some(s) = VC_SESSIONS.lock().unwrap().get_mut(&computer_id) {
        s.url = req.url.clone();
        (StatusCode::OK, AxumJson(json!({"computer_id": computer_id, "url": req.url, "status": "navigated"})))
    } else {
        (StatusCode::NOT_FOUND, AxumJson(json!({"detail": "Bilgisayar bulunamadi"})))
    }
}

pub async fn vc_click(
    State(_state): State<Arc<AppState>>,
    Path(computer_id): Path<String>,
    AxumJson(req): AxumJson<crate::models::VirtualComputerClickRequest>,
) -> (StatusCode, AxumJson<Value>) {
    if VC_SESSIONS.lock().unwrap().contains_key(&computer_id) {
        (StatusCode::OK, AxumJson(json!({"computer_id": computer_id, "selector": req.selector, "status": "clicked"})))
    } else {
        (StatusCode::NOT_FOUND, AxumJson(json!({"detail": "Bilgisayar bulunamadi"})))
    }
}

pub async fn vc_type(
    State(_state): State<Arc<AppState>>,
    Path(computer_id): Path<String>,
    AxumJson(req): AxumJson<crate::models::VirtualComputerTypeRequest>,
) -> (StatusCode, AxumJson<Value>) {
    if let Some(s) = VC_SESSIONS.lock().unwrap().get_mut(&computer_id) {
        s.content.push_str(&req.text);
        s.content.push_str("\n");
        (StatusCode::OK, AxumJson(json!({"computer_id": computer_id, "text": req.text, "status": "typed"})))
    } else {
        (StatusCode::NOT_FOUND, AxumJson(json!({"detail": "Bilgisayar bulunamadi"})))
    }
}

pub async fn vc_evaluate(
    State(_state): State<Arc<AppState>>,
    Path(computer_id): Path<String>,
    AxumJson(req): AxumJson<crate::models::VirtualComputerEvaluateRequest>,
) -> (StatusCode, AxumJson<Value>) {
    if VC_SESSIONS.lock().unwrap().contains_key(&computer_id) {
        (StatusCode::OK, AxumJson(json!({"computer_id": computer_id, "result": format!("eval({})", req.script), "status": "ok"})))
    } else {
        (StatusCode::NOT_FOUND, AxumJson(json!({"detail": "Bilgisayar bulunamadi"})))
    }
}

pub async fn vc_rename(
    State(_state): State<Arc<AppState>>,
    Path(computer_id): Path<String>,
    AxumJson(payload): AxumJson<Value>,
) -> (StatusCode, AxumJson<Value>) {
    if let Some(s) = VC_SESSIONS.lock().unwrap().get_mut(&computer_id) {
        let name = payload.get("name").and_then(|v| v.as_str()).unwrap_or(&s.name).to_string();
        s.name = name.clone();
        (StatusCode::OK, AxumJson(json!({"computer_id": computer_id, "name": name, "status": "renamed"})))
    } else {
        (StatusCode::NOT_FOUND, AxumJson(json!({"detail": "Bilgisayar bulunamadi"})))
    }
}
