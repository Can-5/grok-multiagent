//! WebSocket: cift pencere sohbet senkronizasyonu ve yazma gostergesi (typing).
//! axum 0.8: WebSocketUpgrade (FromRequestParts) + State + Path birlestirilebilir.
//! on_upgrade() icinde WebSocket akisi elde edilir.

use axum::{
    extract::{Path, State, ws::{Message as WsMessage, WebSocketUpgrade}},
    http::StatusCode,
    Json,
};
use serde_json::{json, Value};
use std::sync::Arc;
use tokio::sync::broadcast;
use futures_util::{sink::SinkExt, stream::StreamExt as _};

use crate::state::AppState;

/// WebSocket handler: /ws/chat/{session_id}
pub async fn ws_chat(
    ws: WebSocketUpgrade,
    State(state): State<Arc<AppState>>,
    Path(session_id): Path<String>,
) -> impl axum::response::IntoResponse {
    ws.on_upgrade(move |socket| {
        let state = state.clone();
        let session_id = session_id.clone();
        async move {
            let mut rx = state.ws_tx.subscribe();
            let ws_tx = state.ws_tx.clone();
            let (mut sender, mut receiver) = socket.split();
            let session_id_rx = session_id.clone();

            // Gorev 1: broadcast kanali -> WebSocket (diger pencerelerden gelen mesajlar)
            let rx_task = tokio::spawn(async move {
                while let Ok(msg) = rx.recv().await {
                    if let Ok(val) = serde_json::from_str::<Value>(&msg) {
                        if val.get("session_id").and_then(|v| v.as_str()) == Some(session_id_rx.as_str()) {
                            if sender.send(WsMessage::Text(msg.into())).await.is_err() {
                                break;
                            }
                        }
                    }
                }
            });

            // Gorev 2: WebSocket -> Broadcast (bu pencere'den gelen mesajlar)
            let tx_task = tokio::spawn(async move {
                while let Some(Ok(msg)) = receiver.next().await {
                    match msg {
                        WsMessage::Text(text) => {
                            let _ = ws_tx.send(text.to_string());
                        }
                        WsMessage::Close(_) => break,
                        _ => {}
                    }
                }
                let _ = ws_tx.send(json!({
                    "type": "disconnect",
                    "session_id": session_id,
                }).to_string());
            });

            let _ = tokio::join!(rx_task, tx_task);
        }
    })
}

/// POST /api/ws/broadcast-typing — yazma durumunu yay
pub async fn broadcast_typing(
    State(state): State<Arc<AppState>>,
    Json(req): Json<Value>,
) -> (StatusCode, Json<Value>) {
    let msg = json!({
        "type": "typing",
        "session_id": req.get("session_id").and_then(|v| v.as_str()).unwrap_or(""),
        "agent_name": req.get("agent_name").and_then(|v| v.as_str()).unwrap_or("user"),
        "is_typing": req.get("is_typing").and_then(|v| v.as_bool()).unwrap_or(false),
    });
    let _ = state.ws_tx.send(msg.to_string());
    (StatusCode::OK, Json(json!({"status": "ok"})))
}

/// POST /api/ws/broadcast-message — yeni mesaji diger pencerelere yay
pub async fn broadcast_ws_message(
    State(state): State<Arc<AppState>>,
    Json(req): Json<Value>,
) -> (StatusCode, Json<Value>) {
    let _ = state.ws_tx.send(req.to_string());
    (StatusCode::OK, Json(json!({"status": "ok"})))
}
