use serde::{Deserialize, Serialize};
use std::fs;
use std::path::{Path, PathBuf};

use crate::paths::{data_dir, default_download_dir};

pub const APP_VERSION: &str = "2.0.0";
pub const DEFAULT_GITHUB_REPO_URL: &str = "https://github.com/jokwa135/GetRip";

fn default_output_dir() -> String {
    default_download_dir().to_string_lossy().to_string()
}
fn default_format() -> String {
    "video:best:mp4".to_string()
}
fn default_filename_template() -> String {
    "%(title)s.%(ext)s".to_string()
}
fn default_theme() -> String {
    "dark".to_string()
}
fn default_accent() -> String {
    "mint".to_string()
}
fn default_backdrop() -> String {
    "forest".to_string()
}
fn default_shell_color() -> String {
    String::new()
}
fn default_shell_opacity() -> u8 {
    94
}
fn default_false() -> bool {
    false
}
fn default_true() -> bool {
    true
}
fn default_cookies_browser() -> String {
    "none".to_string()
}
fn default_impersonate_mode() -> String {
    "auto".to_string()
}
fn default_sub_langs() -> String {
    "en.*,-live_chat".to_string()
}
fn default_max_concurrent() -> u8 {
    3
}
fn default_concurrent_fragments() -> u8 {
    4
}
fn default_retries() -> u8 {
    10
}
fn default_ytdlp_channel() -> String {
    "stable".to_string()
}
fn default_github_url() -> String {
    DEFAULT_GITHUB_REPO_URL.to_string()
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(default)]
pub struct AppConfig {
    #[serde(default = "default_output_dir")]
    pub output_dir: String,
    #[serde(default = "default_format")]
    pub default_format: String,
    #[serde(default = "default_filename_template")]
    pub filename_template: String,
    #[serde(default = "default_theme")]
    pub theme: String,
    #[serde(default = "default_accent")]
    pub accent: String,
    #[serde(default = "default_backdrop")]
    pub backdrop: String,
    #[serde(default = "default_shell_color")]
    pub shell_color: String,
    #[serde(default = "default_shell_opacity")]
    pub shell_opacity: u8,
    #[serde(default = "default_false")]
    pub reduced_motion: bool,
    #[serde(default = "default_cookies_browser")]
    pub cookies_browser: String,
    #[serde(default)]
    pub cookies_file: String,
    #[serde(default = "default_impersonate_mode")]
    pub impersonate_mode: String,
    #[serde(default = "default_true")]
    pub geo_bypass: bool,
    #[serde(default = "default_true")]
    pub remote_ejs: bool,
    #[serde(default = "default_true")]
    pub embed_metadata: bool,
    #[serde(default = "default_false")]
    pub embed_subs: bool,
    #[serde(default = "default_sub_langs")]
    pub sub_langs: String,
    #[serde(default = "default_true")]
    pub embed_chapters: bool,
    #[serde(default = "default_false")]
    pub allow_playlist: bool,
    #[serde(default = "default_false")]
    pub sponsorblock_remove: bool,
    #[serde(default = "default_max_concurrent")]
    pub max_concurrent: u8,
    #[serde(default = "default_concurrent_fragments")]
    pub concurrent_fragments: u8,
    #[serde(default = "default_retries")]
    pub retries: u8,
    #[serde(default)]
    pub rate_limit: String,
    #[serde(default)]
    pub proxy: String,
    #[serde(default)]
    pub extra_args: String,
    #[serde(default = "default_ytdlp_channel")]
    pub ytdlp_channel: String,
    #[serde(default = "default_github_url")]
    pub github_repo_url: String,
}

impl Default for AppConfig {
    fn default() -> Self {
        Self {
            output_dir: default_output_dir(),
            default_format: default_format(),
            filename_template: default_filename_template(),
            theme: default_theme(),
            accent: default_accent(),
            backdrop: default_backdrop(),
            shell_color: default_shell_color(),
            shell_opacity: default_shell_opacity(),
            reduced_motion: false,
            cookies_browser: default_cookies_browser(),
            cookies_file: String::new(),
            impersonate_mode: default_impersonate_mode(),
            geo_bypass: true,
            remote_ejs: true,
            embed_metadata: true,
            embed_subs: false,
            sub_langs: default_sub_langs(),
            embed_chapters: true,
            allow_playlist: false,
            sponsorblock_remove: false,
            max_concurrent: 3,
            concurrent_fragments: 4,
            retries: 10,
            rate_limit: String::new(),
            proxy: String::new(),
            extra_args: String::new(),
            ytdlp_channel: default_ytdlp_channel(),
            github_repo_url: default_github_url(),
        }
    }
}

impl AppConfig {
    pub fn normalized(mut self) -> Self {
        self.shell_opacity = self.shell_opacity.clamp(55, 100);
        self.max_concurrent = self.max_concurrent.clamp(1, 6);
        self.concurrent_fragments = self.concurrent_fragments.clamp(1, 16);
        self.retries = self.retries.clamp(1, 30);
        if self.output_dir.trim().is_empty() {
            self.output_dir = default_output_dir();
        }
        if self.filename_template.trim().is_empty() {
            self.filename_template = default_filename_template();
        }
        if !matches!(self.impersonate_mode.as_str(), "auto" | "always" | "off") {
            self.impersonate_mode = "auto".to_string();
        }
        if !matches!(self.ytdlp_channel.as_str(), "stable" | "nightly") {
            self.ytdlp_channel = "stable".to_string();
        }
        if !matches!(self.theme.as_str(), "dark" | "light") {
            self.theme = "dark".to_string();
        }
        if self.sub_langs.trim().is_empty() {
            self.sub_langs = default_sub_langs();
        }
        if self.github_repo_url.trim().is_empty() {
            self.github_repo_url = default_github_url();
        }
        self
    }
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(default)]
pub struct HistoryEntry {
    pub title: String,
    pub url: String,
    pub format: String,
    pub filepath: Option<String>,
    pub filesize: u64,
    pub date: String,
    pub site: String,
}

impl Default for HistoryEntry {
    fn default() -> Self {
        Self {
            title: String::new(),
            url: String::new(),
            format: String::new(),
            filepath: None,
            filesize: 0,
            date: String::new(),
            site: String::new(),
        }
    }
}

pub fn config_path() -> PathBuf {
    data_dir().join("config.json")
}

pub fn history_path() -> PathBuf {
    data_dir().join("history.json")
}

pub fn write_json_atomic<T: Serialize>(path: &Path, value: &T) -> Result<(), String> {
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent).map_err(|e| format!("Failed creating data dir: {e}"))?;
    }
    let tmp = path.with_extension("json.tmp");
    let body = serde_json::to_string_pretty(value).map_err(|e| format!("Serialize error: {e}"))?;
    fs::write(&tmp, body).map_err(|e| format!("Write temp error: {e}"))?;
    fs::rename(&tmp, path).map_err(|e| format!("Rename error: {e}"))?;
    Ok(())
}

pub fn load_config() -> AppConfig {
    let path = config_path();
    if let Ok(raw) = fs::read_to_string(&path) {
        if let Ok(parsed) = serde_json::from_str::<AppConfig>(&raw) {
            return parsed.normalized();
        }
    }
    AppConfig::default().normalized()
}

pub fn save_config(cfg: &AppConfig) -> Result<AppConfig, String> {
    let next = cfg.clone().normalized();
    write_json_atomic(&config_path(), &next)?;
    Ok(next)
}

pub fn load_history() -> Vec<HistoryEntry> {
    let path = history_path();
    if let Ok(raw) = fs::read_to_string(&path) {
        if let Ok(parsed) = serde_json::from_str::<Vec<HistoryEntry>>(&raw) {
            return parsed;
        }
    }
    Vec::new()
}

pub fn save_history(entries: &[HistoryEntry]) -> Result<(), String> {
    write_json_atomic(&history_path(), &entries)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn loads_legacy_config_json_with_defaults() {
        let legacy = r#"{
          "output_dir": "D:/Downloads",
          "default_format": "best",
          "filename_template": "%(upload_date)s.%(ext)s",
          "theme": "light",
          "accent": "magenta",
          "backdrop": "graphite",
          "cookies_browser": "none"
        }"#;
        let parsed: AppConfig = serde_json::from_str(legacy).unwrap();
        let norm = parsed.normalized();
        assert_eq!(norm.output_dir, "D:/Downloads");
        assert_eq!(norm.default_format, "best");
        assert_eq!(norm.theme, "light");
        assert_eq!(norm.max_concurrent, 3);
        assert!(norm.geo_bypass);
        assert!(norm.remote_ejs);
        assert_eq!(norm.impersonate_mode, "auto");
        assert_eq!(norm.ytdlp_channel, "stable");
    }

    #[test]
    fn atomic_roundtrip_preserves_history() {
        let dir = std::env::temp_dir().join(format!("getrip_cfg_test_{}", std::process::id()));
        let file = dir.join("history.json");
        let entries = vec![HistoryEntry {
            title: "Sample".into(),
            url: "https://example.com".into(),
            format: "video:best:mp4".into(),
            filepath: Some("D:\\Sample.mp4".into()),
            filesize: 42,
            date: "2026-12-14T00:00:00".into(),
            site: "youtube".into(),
        }];
        write_json_atomic(&file, &entries).unwrap();
        let read: Vec<HistoryEntry> =
            serde_json::from_str(&fs::read_to_string(&file).unwrap()).unwrap();
        assert_eq!(read, entries);
        let _ = fs::remove_dir_all(&dir);
    }
}
