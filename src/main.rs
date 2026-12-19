//! Giriş noktası: Axum sunucu, CORS, statik dosya servisi ve tüm route'lar.

use axum::{
    routing::{get, post, delete},
    Router,
    http::{Method, HeaderValue},
};
use tower_http::cors::{CorsLayer, Any};
use tower_http::services::ServeDir;
use std::net::SocketAddr;
use std::sync::Arc;
use std::path::PathBuf;

use crate::db::open_db;
use crate::state::AppState;
use crate::routes::*;
use crate::routes::agents::seed_default_agents;

mod db;
mod models;
mod routes;
mod state;

#[tokio::main]
async fn main() {
    tracing_subscriber::fmt()
        .with_env_filter(
            tracing_subscriber::EnvFilter::from_default_env()
                .add_directive("grok_multiagent=info".parse().unwrap())
                .add_directive("axum::rejection=trace".parse().unwrap())
        )
        .init();

    let data_dir = std::env::var("GROK_DATA_DIR")
        .ok()
        .map(PathBuf::from)
        .unwrap_or_else(|| std::env::current_dir().unwrap_or_else(|_| std::env::temp_dir()).join("data"));
    std::fs::create_dir_all(&data_dir).expect("data dir olusturulamadi");

    let db_path = data_dir.join("grok_multiagent.db");
    let db = open_db(&db_path).expect("veritabani acilamadi");

    {
        let conn = db.lock().unwrap();
        seed_default_agents(&conn).expect("ajan tohumlama basarisiz");
    }

    let state = Arc::new(AppState::new(db, data_dir));
    let state_clone = state.clone();

    let api = Router::new().with_state(state_clone.clone())
        .route("/agents", get(crate::routes::agents::list_agents))
        .route("/agents/custom", post(crate::routes::agents::create_custom_agent))
        .route("/chat", post(crate::routes::chat::chat))
        .route("/chat/sessions", get(crate::routes::chat::list_chat_sessions))
        .route("/chat/search", get(crate::routes::chat::search_chat))
        .route("/chat/history/{session_id}", get(crate::routes::chat::chat_history))
        .route("/chat/export/{session_id}", get(crate::routes::chat::export_chat))
        .route("/chat/session/{session_id}", delete(crate::routes::chat::delete_chat_session))
        .route("/chat/session/{session_id}/title", post(crate::routes::chat::rename_chat_session))
        .route("/chat/broadcast", post(crate::routes::chat::broadcast_message))
        .route("/chat/session/{session_id}/archive", post(crate::routes::chat::archive_session))
        .route("/chat/session/{session_id}/favorite", post(crate::routes::chat::favorite_session))
        .route("/chat/message/{session_id}/{index}", post(crate::routes::chat::edit_chat_message))
        .route("/chat/message/{session_id}/{index}", delete(crate::routes::chat::delete_chat_message))
        .route("/chat/reactions/{session_id}/{index}", post(crate::routes::chat::toggle_chat_reaction))
        .route("/chat/pinned/{session_id}/{index}", post(crate::routes::chat::toggle_chat_pin))
        .route("/chat/message/{session_id}/{index}/reply", post(crate::routes::chat::reply_chat_message))
        .route("/chat/message/{session_id}/{index}/copy", post(crate::routes::chat::copy_chat_message))
        .route("/chat/message/{session_id}/{index}/star", post(crate::routes::chat::star_chat_message))
        .route("/chat/message/{session_id}/{index}/forward", post(crate::routes::chat::forward_chat_message))
        .route("/chat/session/{session_id}/clone", post(crate::routes::chat::clone_chat_session))
        .route("/chat/session/{session_id}/merge/{target_session_id}", post(crate::routes::chat::merge_chat_sessions))
        .route("/chat/session/{session_id}/tags", post(crate::routes::chat::set_session_tags_endpoint))
        .route("/chat/session/{session_id}/color", post(crate::routes::chat::set_session_color_endpoint))
        .route("/chat/session/{session_id}/folder", post(crate::routes::chat::set_session_folder_endpoint))
        .route("/chat/session/bulk_export", get(crate::routes::chat::bulk_export_sessions_endpoint))
        .route("/chat/session/import", post(crate::routes::chat::import_sessions_endpoint))
        .route("/chat/session/{session_id}/stats", get(crate::routes::chat::session_stats_endpoint))
        .route("/templates", get(crate::routes::chat::list_templates))
        .route("/templates", post(crate::routes::chat::create_template))
        .route("/templates/{{template_id}}", delete(crate::routes::chat::delete_template))
        .route("/templates/{{template_id}}/load", post(crate::routes::chat::load_template))
        .route("/browser/launch", post(crate::routes::browser::browser_launch))
        .route("/browser/close", post(crate::routes::browser::browser_close))
        .route("/browser/close_all", post(crate::routes::browser::browser_close_all))
        .route("/browser/goto", post(crate::routes::browser::browser_goto))
        .route("/browser/click", post(crate::routes::browser::browser_click))
        .route("/browser/type", post(crate::routes::browser::browser_type))
        .route("/browser/press", post(crate::routes::browser::browser_press))
        .route("/browser/screenshot", post(crate::routes::browser::browser_screenshot))
        .route("/browser/content", post(crate::routes::browser::browser_content))
        .route("/browser/evaluate", post(crate::routes::browser::browser_evaluate))
        .route("/browser/navigate", post(crate::routes::browser::browser_navigate))
        .route("/browser/sessions", get(crate::routes::browser::browser_sessions))
        .route("/browser/session/{session_id}", get(crate::routes::browser::browser_session))
        .route("/browser/wait_for_selector/{session_id}", get(crate::routes::browser::browser_wait_for_selector))
        .route("/browser/get_links/{session_id}", get(crate::routes::browser::browser_get_links))
        .route("/browser/get_images/{session_id}", get(crate::routes::browser::browser_get_images))
        .route("/browser/fill_form/{session_id}", post(crate::routes::browser::browser_fill_form))
        .route("/browser/select_dropdown/{session_id}", post(crate::routes::browser::browser_select_dropdown))
        .route("/browser/check_checkbox/{session_id}", post(crate::routes::browser::browser_check_checkbox))
        .route("/browser/hover/{session_id}", post(crate::routes::browser::browser_hover))
        .route("/browser/drag_drop/{session_id}", post(crate::routes::browser::browser_drag_drop))
        .route("/browser/wait_for_navigation", post(crate::routes::browser::browser_wait_for_navigation))
        .route("/system/version", get(crate::routes::system::system_version))
        .route("/system/uptime", get(crate::routes::system::system_uptime))
        .route("/system/backup", post(crate::routes::system::system_backup))
        .route("/system/restore", post(crate::routes::system::system_restore))
        .route("/system/clear_all", post(crate::routes::system::system_clear_all))
        .route("/system/config_export", get(crate::routes::system::system_config_export))
        .route("/system/config_import", post(crate::routes::system::system_config_import))
        .route("/system/logs", get(crate::routes::system::system_logs))
        .route("/system/error_report", post(crate::routes::system::system_error_report))
        .route("/system/feature_flags", get(crate::routes::system::system_feature_flags))
        .route("/kb/categories", post(crate::routes::kb::kb_create_category))
        .route("/kb/categories", get(crate::routes::kb::kb_list_categories))
        .route("/kb/tags", post(crate::routes::kb::kb_create_tag))
        .route("/kb/tags", get(crate::routes::kb::kb_list_tags))
        .route("/kb/items", post(crate::routes::kb::kb_add_item))
        .route("/kb/items", get(crate::routes::kb::kb_list_items))
        .route("/kb/items/{item_id}", get(crate::routes::kb::kb_get_item))
        .route("/kb/items/{item_id}", post(crate::routes::kb::kb_update_item))
        .route("/kb/items/{item_id}", delete(crate::routes::kb::kb_delete_item))
        .route("/kb/search", post(crate::routes::kb::kb_search))
        .route("/kb/items/{item_id}/rate", post(crate::routes::kb::kb_rate_item))
        .route("/kb/stats", get(crate::routes::kb::kb_stats))
        .route("/data-table/tables", post(crate::routes::data_table::dt_create_table))
        .route("/data-table/tables", get(crate::routes::data_table::dt_list_tables))
        .route("/data-table/tables/{table_id}", get(crate::routes::data_table::dt_get_table))
        .route("/data-table/tables/{table_id}/rows", post(crate::routes::data_table::dt_add_row))
        .route("/data-table/tables/{table_id}/rows/bulk", post(crate::routes::data_table::dt_add_rows_bulk))
        .route("/data-table/tables/{table_id}/query", get(crate::routes::data_table::dt_query_table))
        .route("/data-table/tables/{table_id}/rows/{row_id}", post(crate::routes::data_table::dt_update_row))
        .route("/data-table/tables/{table_id}/rows/{row_id}", delete(crate::routes::data_table::dt_delete_row))
        .route("/data-table/tables/{table_id}/export/csv", get(crate::routes::data_table::dt_export_csv))
        .route("/data-table/tables/{table_id}/import/csv", post(crate::routes::data_table::dt_import_csv))
        .route("/data-table/tables/{table_id}", delete(crate::routes::data_table::dt_delete_table))
        .route("/data-table/stats", get(crate::routes::data_table::dt_stats))
        .route("/projects", post(crate::routes::projects::proj_create))
        .route("/projects", get(crate::routes::projects::proj_list))
        .route("/projects/stats", get(crate::routes::projects::proj_stats))
        .route("/virtual-computer/create", post(crate::routes::virtual_computer::vc_create))
        .route("/virtual-computer/list", get(crate::routes::virtual_computer::vc_list))
        .route("/virtual-computer/{computer_id}/start", post(crate::routes::virtual_computer::vc_start))
        .route("/virtual-computer/{computer_id}/stop", post(crate::routes::virtual_computer::vc_stop))
        .route("/virtual-computer/{computer_id}", delete(crate::routes::virtual_computer::vc_delete))
        .route("/virtual-computer/{computer_id}/screen", get(crate::routes::virtual_computer::vc_screen))
        .route("/virtual-computer/{computer_id}/content", get(crate::routes::virtual_computer::vc_content))
        .route("/virtual-computer/{computer_id}/goto", post(crate::routes::virtual_computer::vc_goto))
        .route("/virtual-computer/{computer_id}/click", post(crate::routes::virtual_computer::vc_click))
        .route("/virtual-computer/{computer_id}/type", post(crate::routes::virtual_computer::vc_type))
        .route("/virtual-computer/{computer_id}/evaluate", post(crate::routes::virtual_computer::vc_evaluate))
        .route("/virtual-computer/{computer_id}/rename", post(crate::routes::virtual_computer::vc_rename))
        .route("/ws/chat/{{session_id}}", get(crate::routes::ws::ws_chat))
        .route("/ws/broadcast-typing", post(crate::routes::ws::broadcast_typing))
        .route("/ws/broadcast-message", post(crate::routes::ws::broadcast_ws_message))
        .route("/health", get(|| async { axum::Json(serde_json::json!({"status": "ok"})) }));

    let cors = CorsLayer::new()
        .allow_origin(Any)
        .allow_methods([Method::GET, Method::POST, Method::DELETE, Method::OPTIONS, Method::PUT])
        .allow_headers(Any);

    let app = Router::new()
        .nest("/api", api.clone())
        .merge(api)
        .layer(cors)
        .fallback_service(ServeDir::new("frontend").append_index_html_on_directories(true))
        .with_state(state_clone);

    let addr = SocketAddr::from(([127, 0, 0, 1], 18765));
    tracing::info!("Sunucu baslatiliyor: http://{}", addr);

    let listener = tokio::net::TcpListener::bind(addr).await.expect("port baglanamadi");
    axum::serve(listener, app.into_make_service()).await.expect("sunucu calistirilamadi");
}
