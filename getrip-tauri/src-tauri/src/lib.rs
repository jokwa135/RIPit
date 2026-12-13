pub mod config;
pub mod downloader;
pub mod paths;
pub mod updater;

use config::{
    load_config, load_history, save_config as persist_config, save_history, AppConfig,
    HistoryEntry, APP_VERSION,
};
use downloader::{
    fetch_metadata, run_download_job, DownloadManager, DownloadOptions, MediaMetadata,
};
use std::path::Path;
use std::sync::{Arc, Mutex};
use tauri::{AppHandle, State};
use updater::{check_ytdlp_update, diagnose_env, update_ytdlp, EnvDiagnostics, UpdateCheckResult, UpdateResult};

pub struct AppState {
    pub config: Mutex<AppConfig>,
    pub history: Arc<Mutex<Vec<HistoryEntry>>>,
}

#[tauri::command]
fn get_app_version() -> &'static str {
    APP_VERSION
}

#[tauri::command]
fn get_config(state: State<AppState>) -> AppConfig {
    state.config.lock().unwrap().clone()
}

#[tauri::command]
fn save_config(state: State<AppState>, config: AppConfig) -> Result<AppConfig, String> {
    let saved = persist_config(&config)?;
    *state.config.lock().unwrap() = saved.clone();
    Ok(saved)
}

#[tauri::command]
fn get_history(state: State<AppState>) -> Vec<HistoryEntry> {
    state.history.lock().unwrap().clone()
}

#[tauri::command]
fn remove_history_item(state: State<AppState>, index: usize) -> Result<Vec<HistoryEntry>, String> {
    let mut list = state.history.lock().unwrap();
    if index < list.len() {
        list.remove(index);
        save_history(&list)?;
    }
    Ok(list.clone())
}

#[tauri::command]
fn clear_history(state: State<AppState>) -> Result<Vec<HistoryEntry>, String> {
    let mut list = state.history.lock().unwrap();
    list.clear();
    save_history(&list)?;
    Ok(Vec::new())
}

#[tauri::command]
fn pick_folder(initial: Option<String>) -> Option<String> {
    let mut dialog = rfd::FileDialog::new();
    if let Some(dir) = initial.filter(|s| !s.trim().is_empty() && Path::new(s).is_dir()) {
        dialog = dialog.set_directory(dir);
    }
    dialog
        .pick_folder()
        .map(|p| p.to_string_lossy().to_string())
}

#[tauri::command]
fn pick_cookies_file(initial: Option<String>) -> Option<String> {
    let mut dialog = rfd::FileDialog::new().add_filter("Cookies text", &["txt"]);
    if let Some(file) = initial.filter(|s| !s.trim().is_empty()) {
        if let Some(parent) = Path::new(&file).parent().filter(|p| p.is_dir()) {
            dialog = dialog.set_directory(parent);
        }
    }
    dialog.pick_file().map(|p| p.to_string_lossy().to_string())
}

#[tauri::command]
fn open_path(path: String) -> Result<(), String> {
    let p = Path::new(&path);
    if !p.exists() {
        return Err("Path does not exist.".into());
    }
    open::that(p).map_err(|e| format!("Could not open path: {e}"))
}

#[tauri::command]
fn reveal_in_folder(path: String) -> Result<(), String> {
    let p = Path::new(&path);
    if !p.exists() {
        return Err("File not found.".into());
    }
    #[cfg(windows)]
    {
        let norm = path.replace('/', "\\");
        std::process::Command::new("explorer")
            .args(["/select,", &norm])
            .spawn()
            .map_err(|e| format!("Could not open Explorer: {e}"))?;
        return Ok(());
    }
    #[cfg(not(windows))]
    {
        let parent = p.parent().unwrap_or(p);
        open::that(parent).map_err(|e| format!("Could not open folder: {e}"))
    }
}

#[tauri::command]
fn open_external_url(url: String) -> Result<(), String> {
    if !url.starts_with("https://") && !url.starts_with("http://") {
        return Err("Invalid URL scheme.".into());
    }
    open::that(&url).map_err(|e| format!("Could not open URL: {e}"))
}

#[tauri::command]
async fn fetch_media_metadata(
    state: State<'_, AppState>,
    url: String,
    playlist: Option<bool>,
) -> Result<MediaMetadata, String> {
    let cfg = state.config.lock().unwrap().clone();
    let use_playlist = playlist.unwrap_or(cfg.allow_playlist);
    fetch_metadata(url, use_playlist, cfg).await
}

#[tauri::command]
async fn start_download(
    app: AppHandle,
    state: State<'_, AppState>,
    id: String,
    url: String,
    format: String,
    output_dir: String,
    template: String,
    title: String,
    site: String,
    options: Option<DownloadOptions>,
) -> Result<(), String> {
    let cfg = state.config.lock().unwrap().clone();
    let history = state.history.clone();
    let opts = options.unwrap_or_default();
    tauri::async_runtime::spawn(async move {
        run_download_job(
            app, id, url, format, output_dir, template, title, site, cfg, opts, history,
        )
        .await;
    });
    Ok(())
}

#[tauri::command]
fn cancel_download(manager: State<DownloadManager>, id: String) -> bool {
    manager.cancel(&id)
}

#[tauri::command]
fn active_download_count(manager: State<DownloadManager>) -> usize {
    manager.active_count()
}

#[tauri::command]
async fn get_env_diagnostics() -> EnvDiagnostics {
    tokio::task::spawn_blocking(diagnose_env)
        .await
        .unwrap_or_else(|_| diagnose_env())
}

#[tauri::command]
async fn check_ytdlp_updates(channel: String) -> Result<UpdateCheckResult, String> {
    tokio::task::spawn_blocking(move || check_ytdlp_update(&channel))
        .await
        .map_err(|e| e.to_string())?
}

#[tauri::command]
async fn run_ytdlp_update(channel: String) -> UpdateResult {
    tokio::task::spawn_blocking(move || update_ytdlp(&channel))
        .await
        .unwrap_or_else(|e| UpdateResult {
            ok: false,
            version: String::new(),
            path: String::new(),
            message: e.to_string(),
        })
}

pub fn run() {
    let cfg = load_config();
    let history = load_history();
    let state = AppState {
        config: Mutex::new(cfg),
        history: Arc::new(Mutex::new(history)),
    };

    tauri::Builder::default()
        .manage(state)
        .manage(DownloadManager::default())
        .invoke_handler(tauri::generate_handler![
            get_app_version,
            get_config,
            save_config,
            get_history,
            remove_history_item,
            clear_history,
            pick_folder,
            pick_cookies_file,
            open_path,
            reveal_in_folder,
            open_external_url,
            fetch_media_metadata,
            start_download,
            cancel_download,
            active_download_count,
            get_env_diagnostics,
            check_ytdlp_updates,
            run_ytdlp_update,
        ])
        .run(tauri::generate_context!())
        .expect("error while running GetRip");
}
