//! Uygulama durumu (AppState): veritabani ve yapilandirma.

use crate::db::Db;
use std::path::PathBuf;
use tokio::sync::broadcast;

#[derive(Clone)]
pub struct AppState {
    pub db: Db,
    pub data_dir: PathBuf,
    /// WebSocket cift pencere senkronizasyonu icin broadcast kanali
    pub ws_tx: broadcast::Sender<String>,
}

impl AppState {
    pub fn new(db: Db, data_dir: PathBuf) -> Self {
        let (ws_tx, _rx) = broadcast::channel(128);
        Self { db, data_dir, ws_tx }
    }
}
