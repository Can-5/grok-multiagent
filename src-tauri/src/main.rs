#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use serde::{Deserialize, Serialize};
use std::mem;
use std::path::PathBuf;
use std::process::{Command, Stdio};
use std::sync::Mutex;
use std::thread;
use std::time::Duration;
use tauri::State;

/// Kalıcı arka uç (FastAPI/uvicorn) portu.
struct BackendPort(Mutex<u16>);

#[derive(Clone, Serialize, Deserialize)]
struct OpenWindowResult {
    ok: bool,
    label: String,
    message: String,
}

/// Proje kök dizinini bulur: mevcut çalıştırılabilir dosyadan yukarıya doğru
/// `src/main.py` dosyasını arar.
fn find_project_root() -> PathBuf {
    let dir = std::env::current_exe()
        .ok()
        .and_then(|p| p.parent().map(|p| p.to_path_buf()))
        .unwrap_or_else(|| std::env::current_dir().unwrap_or_default());
    let mut cur = dir;
    for _ in 0..12 {
        if cur.join("src").join("main.py").exists() {
            return cur;
        }
        if !cur.pop() {
            break;
        }
    }
    std::env::current_dir().unwrap_or_default()
}

fn spawn_backend(root: &PathBuf, port: u16) -> Result<std::process::Child, String> {
    let python = std::env::var("GROK_PYTHON").unwrap_or_else(|_| "python".to_string());
    let child = Command::new(&python)
        .arg("-m")
        .arg("uvicorn")
        .arg("src.main:app")
        .arg("--host")
        .arg("127.0.0.1")
        .arg("--port")
        .arg(port.to_string())
        .current_dir(root)
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .map_err(|e| format!("Arka uç başlatılamadı ({python}): {e}"))?;
    Ok(child)
}

/// Arka ucu sağlık kontrolüyle bekler (GET /agents).
fn wait_for_healthy(port: u16, timeout_secs: u64) -> Result<(), String> {
    let url = format!("http://127.0.0.1:{}/agents", port);
    let client = reqwest::blocking::Client::new();
    let start = std::time::Instant::now();
    while start.elapsed() < Duration::from_secs(timeout_secs) {
        if let Ok(resp) = client.get(&url).send() {
            if resp.status().is_success() {
                return Ok(());
            }
        }
        thread::sleep(Duration::from_millis(300));
    }
    Err(format!("Arka ucu {timeout_secs} saniyede sağlıklı hale getiremedim: {url}"))
}

#[tauri::command]
fn get_backend_port(state: State<'_, BackendPort>) -> Result<u16, String> {
    // Zaten başlatılmışsa portu dön.
    {
        let p = state.0.lock().unwrap();
        if *p != 0 {
            return Ok(*p);
        }
    }
    let port: u16 = 18765;
    let root = find_project_root();
    match spawn_backend(&root, port) {
        Ok(mut child) => {
            if wait_for_healthy(port, 20).is_ok() {
                let mut p = state.0.lock().unwrap();
                *p = port;
                // İşlemci işlemini orphan olarak yaşat (drop edildiğinde sonlandırılmasın).
                mem::forget(child);
                Ok(port)
            } else {
                let _ = child.kill();
                Err(format!("Arka ucu 20 saniyede sağlıklı hale getiremedim."))
            }
        }
        Err(e) => Err(e),
    }
}

#[tauri::command]
fn open_agent_window(app: tauri::AppHandle<tauri::Wry>, agent_name: String) -> Result<OpenWindowResult, String> {
    let label = format!("agent-{}", agent_name);
    let url = format!("index.html?agent={}", agent_name);
    let _window = tauri::WebviewWindowBuilder::new(&app, &label, tauri::WebviewUrl::App(url.into()))
        .title(format!("{} — Grok Multi-Agent", agent_name))
        .inner_size(900.0, 700.0)
        .resizable(true)
        .maximizable(true)
        .build()
        .map_err(|e| format!("Pencere açılamadı: {e}"))?;
    Ok(OpenWindowResult {
        ok: true,
        label,
        message: format!("{} ajanı için yeni pencere açıldı.", agent_name),
    })
}

fn main() {
    let _ = tauri::Builder::<tauri::Wry>::default()
        .manage(BackendPort(Mutex::new(0)))
        .setup(|_app| {
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![get_backend_port, open_agent_window])
        .run(tauri::generate_context!());
}
