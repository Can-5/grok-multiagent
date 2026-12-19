//! Tarayici route'lari (mock gercekleme — Playwright bagimliligi olmadan).

use axum::{
    extract::{State, Json, Path},
    http::StatusCode,
    response::IntoResponse,
};
use serde_json::{json, Value};
use std::sync::Arc;
use std::collections::HashMap;

use crate::{db, state::AppState};
use crate::models::*;

lazy_static::lazy_static! {
    static ref BROWSER_SESSIONS: std::sync::Mutex<HashMap<String, BrowserSession>> = std::sync::Mutex::new(HashMap::new());
}

#[derive(Clone, Debug)]
struct BrowserSession {
    id: String,
    url: String,
    title: String,
    created_at: String,
}

pub async fn browser_launch(
    State(_state): State<Arc<AppState>>,
    Json(_req): Json<BrowserLaunchRequest>,
) -> impl IntoResponse {
    let id = db::new_id();
    let now = db::now_iso();
    BROWSER_SESSIONS.lock().unwrap().insert(id.clone(), BrowserSession { id: id.clone(), url: "about:blank".into(), title: "Yeni Sekme".into(), created_at: now });
    (StatusCode::OK, Json(json!({"session_id": id, "status": "launched", "headless": true})))
}

pub async fn browser_close(
    State(_state): State<Arc<AppState>>,
    Json(req): Json<BrowserGotoRequest>,
) -> impl IntoResponse {
    BROWSER_SESSIONS.lock().unwrap().remove(&req.session_id);
    (StatusCode::OK, Json(json!({"closed": true})))
}

pub async fn browser_close_all(State(_state): State<Arc<AppState>>) -> impl IntoResponse {
    let n = BROWSER_SESSIONS.lock().unwrap().len();
    BROWSER_SESSIONS.lock().unwrap().clear();
    (StatusCode::OK, Json(json!({"closed": n})))
}

pub async fn browser_goto(
    State(_state): State<Arc<AppState>>,
    Json(req): Json<BrowserGotoRequest>,
) -> impl IntoResponse {
    if let Some(s) = BROWSER_SESSIONS.lock().unwrap().get_mut(&req.session_id) {
        s.url = req.url.clone();
        s.title = format!("{}", req.url);
        return (StatusCode::OK, Json(json!({"session_id": req.session_id, "url": req.url, "status": "navigated"})));
    }
    (StatusCode::NOT_FOUND, Json(json!({"detail": "Oturum bulunamadi"})))
}

pub async fn browser_click(
    State(_state): State<Arc<AppState>>,
    Json(req): Json<BrowserClickRequest>,
) -> impl IntoResponse {
    if BROWSER_SESSIONS.lock().unwrap().contains_key(&req.session_id) {
        (StatusCode::OK, Json(json!({"session_id": req.session_id, "selector": req.selector, "status": "clicked"})))
    } else {
        (StatusCode::NOT_FOUND, Json(json!({"detail": "Oturum bulunamadi"})))
    }
}

pub async fn browser_type(
    State(_state): State<Arc<AppState>>,
    Json(req): Json<BrowserTypeRequest>,
) -> impl IntoResponse {
    if BROWSER_SESSIONS.lock().unwrap().contains_key(&req.session_id) {
        (StatusCode::OK, Json(json!({"session_id": req.session_id, "text": req.text, "status": "typed"})))
    } else {
        (StatusCode::NOT_FOUND, Json(json!({"detail": "Oturum bulunamadi"})))
    }
}

pub async fn browser_press(
    State(_state): State<Arc<AppState>>,
    Json(req): Json<BrowserPressRequest>,
) -> impl IntoResponse {
    if BROWSER_SESSIONS.lock().unwrap().contains_key(&req.session_id) {
        (StatusCode::OK, Json(json!({"session_id": req.session_id, "key": req.key, "status": "pressed"})))
    } else {
        (StatusCode::NOT_FOUND, Json(json!({"detail": "Oturum bulunamadi"})))
    }
}

pub async fn browser_screenshot(
    State(_state): State<Arc<AppState>>,
    Json(req): Json<BrowserScreenshotRequest>,
) -> impl IntoResponse {
    if BROWSER_SESSIONS.lock().unwrap().contains_key(&req.session_id) {
        (StatusCode::OK, Json(json!({"session_id": req.session_id, "status": "screenshot", "data": "mock-base64"})))
    } else {
        (StatusCode::NOT_FOUND, Json(json!({"detail": "Oturum bulunamadi"})))
    }
}

pub async fn browser_content(
    State(_state): State<Arc<AppState>>,
    Json(req): Json<BrowserGotoRequest>,
) -> impl IntoResponse {
    if BROWSER_SESSIONS.lock().unwrap().contains_key(&req.session_id) {
        (StatusCode::OK, Json(json!({"session_id": req.session_id, "content": "<html><body>mock content</body></html>", "status": "ok"})))
    } else {
        (StatusCode::NOT_FOUND, Json(json!({"detail": "Oturum bulunamadi"})))
    }
}

pub async fn browser_evaluate(
    State(_state): State<Arc<AppState>>,
    Json(req): Json<BrowserEvalRequest>,
) -> impl IntoResponse {
    if BROWSER_SESSIONS.lock().unwrap().contains_key(&req.session_id) {
        (StatusCode::OK, Json(json!({"session_id": req.session_id, "result": format!("eval({})", req.script), "status": "ok"})))
    } else {
        (StatusCode::NOT_FOUND, Json(json!({"detail": "Oturum bulunamadi"})))
    }
}

pub async fn browser_navigate(
    State(_state): State<Arc<AppState>>,
    Json(req): Json<BrowserNavigateRequest>,
) -> impl IntoResponse {
    if let Some(s) = BROWSER_SESSIONS.lock().unwrap().get_mut(&req.session_id) {
        s.url = req.url.clone();
        (StatusCode::OK, Json(json!({"session_id": req.session_id, "url": req.url, "status": "navigated"})))
    } else {
        (StatusCode::NOT_FOUND, Json(json!({"detail": "Oturum bulunamadi"})))
    }
}

pub async fn browser_sessions(State(_state): State<Arc<AppState>>) -> impl IntoResponse {
    let list: Vec<Value> = BROWSER_SESSIONS.lock().unwrap().values().map(|s| json!({"session_id": s.id, "url": s.url, "title": s.title, "created_at": s.created_at})).collect();
    (StatusCode::OK, Json(json!(list)))
}

pub async fn browser_session(
    State(_state): State<Arc<AppState>>,
    Path(session_id): Path<String>,
) -> impl IntoResponse {
    if let Some(s) = BROWSER_SESSIONS.lock().unwrap().get(&session_id) {
        (StatusCode::OK, Json(json!({"session_id": s.id, "url": s.url, "title": s.title, "created_at": s.created_at})))
    } else {
        (StatusCode::NOT_FOUND, Json(json!({"detail": "Oturum bulunamadi"})))
    }
}

pub async fn browser_wait_for_selector(
    State(_state): State<Arc<AppState>>,
    Path(session_id): Path<String>,
    axum::extract::Query(_params): axum::extract::Query<std::collections::HashMap<String, String>>,
) -> impl IntoResponse {
    if BROWSER_SESSIONS.lock().unwrap().contains_key(&session_id) {
        (StatusCode::OK, Json(json!({"session_id": session_id, "status": "found"})))
    } else {
        (StatusCode::NOT_FOUND, Json(json!({"detail": "Oturum bulunamadi"})))
    }
}

pub async fn browser_get_links(
    State(_state): State<Arc<AppState>>,
    Path(session_id): Path<String>,
) -> impl IntoResponse {
    if BROWSER_SESSIONS.lock().unwrap().contains_key(&session_id) {
        (StatusCode::OK, Json(json!({"session_id": session_id, "links": Vec::<String>::new()})))
    } else {
        (StatusCode::NOT_FOUND, Json(json!({"detail": "Oturum bulunamadi"})))
    }
}

pub async fn browser_get_images(
    State(_state): State<Arc<AppState>>,
    Path(session_id): Path<String>,
) -> impl IntoResponse {
    if BROWSER_SESSIONS.lock().unwrap().contains_key(&session_id) {
        (StatusCode::OK, Json(json!({"session_id": session_id, "images": Vec::<String>::new()})))
    } else {
        (StatusCode::NOT_FOUND, Json(json!({"detail": "Oturum bulunamadi"})))
    }
}

pub async fn browser_fill_form(
    State(_state): State<Arc<AppState>>,
    Path(session_id): Path<String>,
    Json(_data): Json<serde_json::Value>,
) -> impl IntoResponse {
    if BROWSER_SESSIONS.lock().unwrap().contains_key(&session_id) {
        (StatusCode::OK, Json(json!({"session_id": session_id, "status": "filled"})))
    } else {
        (StatusCode::NOT_FOUND, Json(json!({"detail": "Oturum bulunamadi"})))
    }
}

pub async fn browser_select_dropdown(
    State(_state): State<Arc<AppState>>,
    Path(session_id): Path<String>,
    Json(_data): Json<serde_json::Value>,
) -> impl IntoResponse {
    if BROWSER_SESSIONS.lock().unwrap().contains_key(&session_id) {
        (StatusCode::OK, Json(json!({"session_id": session_id, "status": "selected"})))
    } else {
        (StatusCode::NOT_FOUND, Json(json!({"detail": "Oturum bulunamadi"})))
    }
}

pub async fn browser_check_checkbox(
    State(_state): State<Arc<AppState>>,
    Path(session_id): Path<String>,
    Json(_data): Json<serde_json::Value>,
) -> impl IntoResponse {
    if BROWSER_SESSIONS.lock().unwrap().contains_key(&session_id) {
        (StatusCode::OK, Json(json!({"session_id": session_id, "status": "checked"})))
    } else {
        (StatusCode::NOT_FOUND, Json(json!({"detail": "Oturum bulunamadi"})))
    }
}

pub async fn browser_hover(
    State(_state): State<Arc<AppState>>,
    Path(session_id): Path<String>,
    Json(_data): Json<serde_json::Value>,
) -> impl IntoResponse {
    if BROWSER_SESSIONS.lock().unwrap().contains_key(&session_id) {
        (StatusCode::OK, Json(json!({"session_id": session_id, "status": "hovered"})))
    } else {
        (StatusCode::NOT_FOUND, Json(json!({"detail": "Oturum bulunamadi"})))
    }
}

pub async fn browser_drag_drop(
    State(_state): State<Arc<AppState>>,
    Path(session_id): Path<String>,
    Json(_data): Json<serde_json::Value>,
) -> impl IntoResponse {
    if BROWSER_SESSIONS.lock().unwrap().contains_key(&session_id) {
        (StatusCode::OK, Json(json!({"session_id": session_id, "status": "dropped"})))
    } else {
        (StatusCode::NOT_FOUND, Json(json!({"detail": "Oturum bulunamadi"})))
    }
}

pub async fn browser_wait_for_navigation(
    State(_state): State<Arc<AppState>>,
    Json(req): Json<BrowserGotoRequest>,
) -> impl IntoResponse {
    if BROWSER_SESSIONS.lock().unwrap().contains_key(&req.session_id) {
        (StatusCode::OK, Json(json!({"session_id": req.session_id, "status": "navigated"})))
    } else {
        (StatusCode::NOT_FOUND, Json(json!({"detail": "Oturum bulunamadi"})))
    }
}
