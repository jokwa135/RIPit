use chrono::Local;
use regex::Regex;
use serde::{Deserialize, Serialize};
use std::collections::{BTreeSet, HashMap};
use std::path::{Path, PathBuf};
use std::process::Stdio;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex, OnceLock};
use std::time::{Duration, Instant};
use tauri::{AppHandle, Emitter, Manager};
use tokio::io::{AsyncBufReadExt, BufReader};
use tokio::process::Command;

use crate::config::{save_history, AppConfig, HistoryEntry};
use crate::isleit;
use crate::paths::{exe_name, tool_path};

pub const VIDEO_QUALITIES: &[&str] = &["best", "2160p", "1440p", "1080p", "720p", "480p", "360p"];
pub const AUDIO_FORMATS: &[&str] = &["mp3", "m4a", "opus", "wav", "flac", "original"];
pub const CONTAINERS: &[&str] = &["mp4", "mkv", "webm"];
const SIDE_EXTS: &[&str] = &[
    ".vtt", ".srt", ".ass", ".lrc", ".json", ".jpg", ".jpeg", ".png", ".webp",
];

#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x0800_0000;

#[cfg(windows)]
mod job {
    use windows::Win32::Foundation::{CloseHandle, HANDLE};
    use windows::Win32::System::JobObjects::{
        AssignProcessToJobObject, CreateJobObjectW, JobObjectExtendedLimitInformation,
        SetInformationJobObject, TerminateJobObject, JOBOBJECT_EXTENDED_LIMIT_INFORMATION,
        JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE,
    };

    pub struct Job(HANDLE);
    unsafe impl Send for Job {}
    unsafe impl Sync for Job {}

    impl Job {
        pub fn new() -> Option<Job> {
            unsafe {
                let handle = CreateJobObjectW(None, windows::core::PCWSTR::null()).ok()?;
                let mut info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION::default();
                info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
                let ok = SetInformationJobObject(
                    handle,
                    JobObjectExtendedLimitInformation,
                    &info as *const _ as *const core::ffi::c_void,
                    std::mem::size_of::<JOBOBJECT_EXTENDED_LIMIT_INFORMATION>() as u32,
                );
                if ok.is_err() {
                    let _ = CloseHandle(handle);
                    return None;
                }
                Some(Job(handle))
            }
        }

        pub fn assign_raw(&self, raw_handle: *mut core::ffi::c_void) -> bool {
            unsafe { AssignProcessToJobObject(self.0, HANDLE(raw_handle)).is_ok() }
        }

        pub fn terminate(&self) {
            unsafe {
                let _ = TerminateJobObject(self.0, 1);
            }
        }
    }

    impl Drop for Job {
        fn drop(&mut self) {
            unsafe {
                let _ = CloseHandle(self.0);
            }
        }
    }
}

pub struct ActiveJob {
    pub cancelled: Arc<AtomicBool>,
    pub paused: Arc<AtomicBool>,
    #[cfg(windows)]
    job: Option<job::Job>,
    #[cfg(unix)]
    pid: Option<u32>,
}

impl ActiveJob {
    fn terminate(&self) {
        #[cfg(windows)]
        if let Some(ref j) = self.job {
            j.terminate();
        }
        #[cfg(unix)]
        if let Some(pid) = self.pid {
            let pgid = -(pid as libc::pid_t);
            unsafe {
                let _ = libc::kill(pgid, libc::SIGTERM);
                let _ = libc::kill(pid as libc::pid_t, libc::SIGTERM);
            }
        }
    }
}

#[derive(Default)]
pub struct DownloadManager {
    pub active: Mutex<HashMap<String, ActiveJob>>,
}

impl DownloadManager {
    pub fn stop(&self, id: &str, pause: bool) -> bool {
        let mut map = self.active.lock().unwrap();
        if let Some(entry) = map.remove(id) {
            if pause {
                entry.paused.store(true, Ordering::SeqCst);
            } else {
                entry.cancelled.store(true, Ordering::SeqCst);
            }
            entry.terminate();
            true
        } else {
            false
        }
    }

    pub fn cancel(&self, id: &str) -> bool {
        self.stop(id, false)
    }

    pub fn pause(&self, id: &str) -> bool {
        self.stop(id, true)
    }

    pub fn cancel_all(&self) {
        let mut map = self.active.lock().unwrap();
        for (_, entry) in map.drain() {
            entry.cancelled.store(true, Ordering::SeqCst);
            entry.terminate();
        }
    }

    pub fn active_count(&self) -> usize {
        self.active.lock().unwrap().len()
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MediaMetadata {
    pub title: String,
    pub uploader: String,
    pub duration: Option<f64>,
    pub thumbnail: Option<String>,
    pub webpage_url: String,
    pub extractor: String,
    pub is_playlist: bool,
    pub playlist_count: Option<u64>,
    pub max_height: Option<u64>,
    pub available_heights: Vec<u64>,
    pub vcodecs: Vec<String>,
    pub acodecs: Vec<String>,
    pub filesize_approx: Option<u64>,
    pub has_video: bool,
    pub impersonate_recommended: bool,
}

#[derive(Debug, Clone, Deserialize, Default)]
#[serde(default)]
pub struct DownloadOptions {
    pub playlist: Option<bool>,
    pub playlist_items: Option<String>,
    pub subs: Option<bool>,
    pub embed: Option<bool>,
    pub thumbnail: Option<bool>,
    pub chapters: Option<bool>,
    pub sponsorblock: Option<bool>,
    pub impersonate: Option<bool>,
    pub trim_start: Option<String>,
    pub trim_end: Option<String>,
}

#[derive(Debug, Clone, Serialize)]
pub struct ProgressEvent {
    pub id: String,
    pub percent: f64,
    pub speed: String,
    pub eta: String,
    pub status: String,
    pub downloaded_bytes: Option<u64>,
    pub total_bytes: Option<u64>,
}

#[derive(Debug, Clone, Serialize)]
pub struct ItemEvent {
    pub id: String,
    pub index: u64,
    pub total: u64,
}

#[derive(Debug, Clone, Serialize)]
pub struct CompleteEvent {
    pub id: String,
    pub filepath: Option<String>,
    pub title: String,
    pub filesize: u64,
    pub entry: HistoryEntry,
}

#[derive(Debug, Clone, Serialize)]
pub struct ErrorEvent {
    pub id: String,
    pub summary: String,
    pub details: String,
}

#[derive(Debug, Clone, Serialize)]
pub struct CancelledEvent {
    pub id: String,
}

#[derive(Debug, Clone, Serialize)]
pub struct PausedEvent {
    pub id: String,
}

#[derive(Debug, PartialEq, Eq)]
pub enum ParsedFormat {
    Audio(String),
    Video { quality: String, container: String },
    Raw(String),
}

fn map_legacy_format(raw: &str) -> &str {
    match raw.trim() {
        "" | "best" => "video:best:mp4",
        "1080p" => "video:1080p:mp4",
        "720p" => "video:720p:mp4",
        "480p" => "video:480p:mp4",
        "mp3" => "audio:mp3",
        "m4a" => "audio:m4a",
        other => other,
    }
}

pub fn parse_format(format_str: &str) -> ParsedFormat {
    let value = map_legacy_format(format_str);
    let parts: Vec<&str> = value.split(':').collect();
    if parts.first() == Some(&"audio") {
        if let Some(&fmt) = parts.get(1) {
            if AUDIO_FORMATS.contains(&fmt) {
                return ParsedFormat::Audio(fmt.to_string());
            }
        }
    }
    if parts.first() == Some(&"video") {
        if let Some(&q) = parts.get(1) {
            if VIDEO_QUALITIES.contains(&q) {
                let container = parts
                    .get(2)
                    .copied()
                    .filter(|c| CONTAINERS.contains(c))
                    .unwrap_or("mp4");
                return ParsedFormat::Video {
                    quality: q.to_string(),
                    container: container.to_string(),
                };
            }
        }
    }
    ParsedFormat::Raw(value.to_string())
}

pub fn format_args(format_str: &str) -> Vec<String> {
    match parse_format(format_str) {
        ParsedFormat::Audio(fmt) => {
            let mut args = vec!["-f", "ba/b", "-x", "--audio-quality", "0"]
                .into_iter()
                .map(String::from)
                .collect::<Vec<_>>();
            if fmt != "original" {
                args.push("--audio-format".into());
                args.push(fmt);
            }
            args
        }
        ParsedFormat::Video { quality, container } => {
            let selector = if quality == "best" {
                "bv*+ba/b".to_string()
            } else {
                let h = &quality[..quality.len() - 1];
                format!("bv*[height<={h}]+ba/b[height<={h}]/b")
            };
            let mut args = vec!["-f".into(), selector];
            match container.as_str() {
                "mp4" => {
                    args.push("-S".into());
                    args.push("res,fps,vcodec:h264,acodec:aac".into());
                    args.push("--merge-output-format".into());
                    args.push("mp4".into());
                }
                "webm" => {
                    args.push("-S".into());
                    args.push("res,fps,vcodec:vp9,acodec:opus".into());
                    args.push("--merge-output-format".into());
                    args.push("webm/mkv".into());
                }
                _ => {
                    args.push("--merge-output-format".into());
                    args.push("mkv".into());
                }
            }
            args
        }
        ParsedFormat::Raw(raw) => vec!["-f".into(), raw],
    }
}

fn timecode_regex() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"^(?:\d{1,2}:)?\d{1,2}:\d{2}(?:\.\d+)?$|^\d+(?:\.\d+)?$").unwrap())
}

/// Builds a yt-dlp `--download-sections` spec (`*START-END`) from optional trim bounds.
pub fn build_download_section(start: Option<&str>, end: Option<&str>) -> Option<String> {
    let s = start.map(str::trim).filter(|v| !v.is_empty());
    let e = end.map(str::trim).filter(|v| !v.is_empty());
    if s.is_none() && e.is_none() {
        return None;
    }
    let re = timecode_regex();
    let s_clean = match s {
        Some(v) if re.is_match(v) => v,
        Some(_) => return None,
        None => "0:00",
    };
    let e_clean = match e {
        Some(v) if re.is_match(v) => v,
        Some(_) => return None,
        None => "inf",
    };
    Some(format!("*{s_clean}-{e_clean}"))
}

pub fn filename_trim_length(output_dir: &str) -> usize {
    let abs_len = std::fs::canonicalize(output_dir)
        .unwrap_or_else(|_| PathBuf::from(output_dir))
        .to_string_lossy()
        .len();
    let budget = 250isize - (abs_len as isize) - 16;
    budget.clamp(50, 200) as usize
}

fn cookie_args(cfg: &AppConfig) -> Vec<String> {
    let file = cfg.cookies_file.trim();
    if !file.is_empty() && Path::new(file).is_file() {
        return vec!["--cookies".into(), file.to_string()];
    }
    let browser = cfg.cookies_browser.trim();
    if !browser.is_empty() && browser != "none" && browser != "off" {
        return vec!["--cookies-from-browser".into(), browser.to_string()];
    }
    Vec::new()
}

fn engine_args(cfg: &AppConfig, deno_path: &Path) -> Vec<String> {
    let mut args = vec!["--no-update".into(), "--encoding".into(), "utf-8".into()];
    if deno_path.is_file() {
        args.push("--js-runtimes".into());
        args.push(format!("deno:{}", deno_path.to_string_lossy()));
    }
    if cfg.remote_ejs {
        args.push("--remote-components".into());
        args.push("ejs:github".into());
    }
    if cfg.geo_bypass {
        args.push("--geo-bypass".into());
    }
    args
}

pub fn build_metadata_args(
    url: &str,
    cfg: &AppConfig,
    deno_path: &Path,
    impersonate: bool,
    playlist: bool,
) -> Vec<String> {
    let mut args = vec![
        "--dump-single-json".into(),
        "--no-warnings".into(),
        "--flat-playlist".into(),
        if playlist {
            "--yes-playlist"
        } else {
            "--no-playlist"
        }
        .into(),
    ];
    args.extend(engine_args(cfg, deno_path));
    args.extend(cookie_args(cfg));
    if !cfg.proxy.trim().is_empty() {
        args.push("--proxy".into());
        args.push(cfg.proxy.trim().to_string());
    }
    if impersonate || cfg.impersonate_mode == "always" {
        args.push("--impersonate".into());
        args.push("chrome".into());
    }
    args.push(url.to_string());
    args
}

#[allow(clippy::too_many_arguments)]
pub fn build_download_args(
    url: &str,
    format_str: &str,
    output_dir: &str,
    template: &str,
    cfg: &AppConfig,
    options: &DownloadOptions,
    ffmpeg_dir: &Path,
    deno_path: &Path,
    impersonate_retry: bool,
) -> Vec<String> {
    let mut args = format_args(format_str);
    args.extend([
        "--continue".into(),
        "--newline".into(),
        "--no-colors".into(),
        "--progress-template".into(),
        "download:download:%(progress)j".into(),
        "--ffmpeg-location".into(),
        ffmpeg_dir.to_string_lossy().to_string(),
    ]);
    args.extend(engine_args(cfg, deno_path));

    let retries = cfg.retries.to_string();
    let frags = cfg.concurrent_fragments.to_string();
    args.extend([
        "--retries".into(),
        retries.clone(),
        "--fragment-retries".into(),
        retries,
        "--extractor-retries".into(),
        "3".into(),
        "--file-access-retries".into(),
        "5".into(),
        "--concurrent-fragments".into(),
        frags,
    ]);

    if !cfg.rate_limit.trim().is_empty() {
        args.push("--limit-rate".into());
        args.push(cfg.rate_limit.trim().to_string());
    }
    if !cfg.proxy.trim().is_empty() {
        args.push("--proxy".into());
        args.push(cfg.proxy.trim().to_string());
    }

    args.extend(cookie_args(cfg));

    let should_impersonate = match cfg.impersonate_mode.as_str() {
        "always" => true,
        "off" => false,
        _ => impersonate_retry || options.impersonate.unwrap_or(false),
    };
    if should_impersonate {
        args.push("--impersonate".into());
        args.push("chrome".into());
    }

    args.extend([
        "--trim-filenames".into(),
        filename_trim_length(output_dir).to_string(),
        "--windows-filenames".into(),
    ]);

    let parsed = parse_format(format_str);
    let is_audio = matches!(parsed, ParsedFormat::Audio(_));

    if let Some(section) =
        build_download_section(options.trim_start.as_deref(), options.trim_end.as_deref())
    {
        args.push("--download-sections".into());
        args.push(section);
        args.push("--force-keyframes-at-cuts".into());
    }

    if options.subs.unwrap_or(cfg.embed_subs) && !is_audio {
        args.extend([
            "--write-subs".into(),
            "--write-auto-subs".into(),
            "--sub-langs".into(),
            cfg.sub_langs.trim().to_string(),
            "--embed-subs".into(),
        ]);
    }
    if options.embed.unwrap_or(cfg.embed_metadata) {
        args.push("--embed-metadata".into());
    }
    if options.thumbnail.unwrap_or(cfg.embed_thumbnail) {
        let skip_thumb = match &parsed {
            ParsedFormat::Audio(a) => a == "wav" || a == "opus",
            ParsedFormat::Video { container, .. } => container == "webm",
            ParsedFormat::Raw(_) => false,
        };
        if !skip_thumb {
            args.push("--embed-thumbnail".into());
        }
    }
    if options.chapters.unwrap_or(cfg.embed_chapters) && !is_audio {
        args.push("--embed-chapters".into());
    }
    if options.sponsorblock.unwrap_or(cfg.sponsorblock_remove) {
        args.extend(["--sponsorblock-remove".into(), "sponsor".into()]);
    }

    let playlist = options.playlist.unwrap_or(cfg.allow_playlist);
    let final_template = if playlist {
        args.push("--yes-playlist".into());
        if let Some(items) = options
            .playlist_items
            .as_deref()
            .map(str::trim)
            .filter(|s| !s.is_empty())
        {
            args.push("--playlist-items".into());
            args.push(items.to_string());
        }
        format!("%(playlist_title,playlist_id|Playlist)s/%(playlist_index)03d - {template}")
    } else {
        args.push("--no-playlist".into());
        template.to_string()
    };

    if !cfg.extra_args.trim().is_empty() {
        if let Some(extra) = shlex::split(cfg.extra_args.trim()) {
            args.extend(extra);
        }
    }

    args.extend([
        "-o".into(),
        final_template,
        "-P".into(),
        output_dir.to_string(),
        url.to_string(),
    ]);
    args
}

fn blocked_regex() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| {
        Regex::new(r"(?i)HTTP Error 403|cloudflare|impersonat|captcha|blocked|Got HTTP Error 429")
            .unwrap()
    })
}

fn item_regex() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"Downloading item (\d+) of (\d+)").unwrap())
}

fn stem_regex() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"\.(?:f[\w.+~-]+|temp)$").unwrap())
}

fn bracket_prefix_regex() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"^\[[^\]]+\]\s*").unwrap())
}

pub fn redact_diagnostics(message: &str) -> String {
    static RE_HEADER: OnceLock<Regex> = OnceLock::new();
    static RE_AUTH: OnceLock<Regex> = OnceLock::new();
    static RE_QUERY: OnceLock<Regex> = OnceLock::new();

    let re_header = RE_HEADER.get_or_init(|| {
        Regex::new(r"(?im)^(.*(?:authorization|cookie|password|token)\s*[:=]).*$").unwrap()
    });
    let re_auth = RE_AUTH.get_or_init(|| Regex::new(r"(https?://)[^\s/@]+:[^\s/@]+@").unwrap());
    let re_query = RE_QUERY.get_or_init(|| Regex::new(r"(https?://[^\s?#]+)[?#][^\s]*").unwrap());

    let s1 = re_header.replace_all(message, "${1} [redacted]");
    let s2 = re_auth.replace_all(&s1, "${1}[redacted]@");
    re_query.replace_all(&s2, "${1}?[redacted]").to_string()
}

pub fn summarize_ytdlp_error(text: &str) -> String {
    let raw = text.split_whitespace().collect::<Vec<_>>().join(" ");
    let low = raw.to_lowercase();
    if low.contains("private video") {
        return "Private video. Enable browser cookies in Settings.".into();
    }
    if low.contains("not a bot") {
        return "Sign-in cookies required for this link.".into();
    }
    if low.contains("sign in")
        || low.contains("login required")
        || low.contains("log in")
        || (low.contains("cookies") && low.contains("--cookies"))
    {
        return "Sign-in required. Enable cookies in Settings.".into();
    }
    if low.contains("not available in your country")
        || low.contains("geo restrict")
        || low.contains("geo-restrict")
    {
        return "Not available in your region.".into();
    }
    if low.contains("drm") {
        return "DRM-protected media cannot be downloaded.".into();
    }
    if low.contains("unsupported url") {
        return "Unsupported link.".into();
    }
    if low.contains("requested format is not available") {
        return "Selected quality unavailable. Try Best.".into();
    }
    if [
        "unable to extract",
        "please report this issue",
        "confirm you are on the latest version",
        "nsig extraction failed",
        "signature extraction failed",
    ]
    .iter()
    .any(|s| low.contains(s))
    {
        return "Extractor outdated. Update yt-dlp in Settings.".into();
    }
    if low.contains("http error 403") {
        return "Download refused (403).".into();
    }
    if low.contains("video unavailable") || low.contains("unavailable") {
        return "Video unavailable.".into();
    }
    if low.contains("playlist") && low.contains("no video") {
        return "Playlist URL contains no videos.".into();
    }
    if raw.is_empty() {
        return "Download failed.".into();
    }
    let lines: Vec<&str> = text
        .lines()
        .map(str::trim)
        .filter(|l| !l.is_empty())
        .collect();
    let msg = lines
        .iter()
        .rfind(|l| l.starts_with("ERROR:"))
        .copied()
        .or_else(|| lines.last().copied())
        .unwrap_or("Download failed.");
    let clean = msg.strip_prefix("ERROR:").map(str::trim).unwrap_or(msg);
    if clean.chars().count() > 180 {
        let short: String = clean.chars().take(180).collect();
        format!("{short}...")
    } else {
        clean.to_string()
    }
}

pub fn parse_output_filepath(line: &str) -> Option<String> {
    if let Some((_, rest)) = line.split_once("Destination:") {
        let p = rest.trim().trim_matches('"').trim_matches('\'');
        if !p.is_empty() {
            return Some(p.to_string());
        }
    }
    if let Some((_, rest)) = line.split_once("Merging formats into") {
        let p = rest.trim().trim_matches('"').trim_matches('\'');
        if !p.is_empty() {
            return Some(p.to_string());
        }
    }
    if let Some((prefix, _)) = line.split_once(" has already been downloaded") {
        let stripped = bracket_prefix_regex().replace(prefix, "");
        let p = stripped.trim().trim_matches('"').trim_matches('\'');
        if !p.is_empty() {
            return Some(p.to_string());
        }
    }
    if line.contains("Moving file") {
        if let Some((_, dest)) = line.split_once(" to ") {
            let p = dest.trim().trim_matches('"').trim_matches('\'');
            if !p.is_empty() {
                return Some(p.to_string());
            }
        }
    }
    None
}

pub fn path_stem(path: &str) -> String {
    let p = Path::new(path);
    let no_ext = match p.extension() {
        Some(ext) => {
            let suffix_len = ext.len() + 1;
            &path[..path.len().saturating_sub(suffix_len)]
        }
        None => path,
    };
    stem_regex().replace(no_ext, "").to_string()
}

pub fn parse_metadata_json(stdout: &str) -> Result<serde_json::Value, String> {
    let text = stdout.trim();
    if text.is_empty() {
        return Err("No metadata returned.".into());
    }
    if let Ok(val) = serde_json::from_str::<serde_json::Value>(text) {
        return Ok(val);
    }
    for line in text.lines().map(str::trim).filter(|l| !l.is_empty()) {
        if let Ok(val) = serde_json::from_str::<serde_json::Value>(line) {
            return Ok(val);
        }
    }
    Err("Invalid metadata returned.".into())
}

fn short_codec_name(raw: &str) -> Option<&'static str> {
    let low = raw.to_ascii_lowercase();
    if low.starts_with("av01") || low.contains("av1") {
        Some("AV1")
    } else if low.starts_with("vp9") || low.starts_with("vp09") {
        Some("VP9")
    } else if low.starts_with("hev") || low.starts_with("hvc") || low.contains("hevc") {
        Some("H.265")
    } else if low.starts_with("avc") || low.contains("h264") {
        Some("H.264")
    } else if low.starts_with("opus") {
        Some("Opus")
    } else if low.starts_with("mp4a") || low.contains("aac") {
        Some("AAC")
    } else if low.contains("flac") {
        Some("FLAC")
    } else {
        None
    }
}

pub struct ParsedProgress {
    pub percent: f64,
    pub speed: String,
    pub eta: String,
    pub status: String,
    pub downloaded_bytes: Option<u64>,
    pub total_bytes: Option<u64>,
}

fn parse_progress_json(line: &str) -> Option<ParsedProgress> {
    let payload = if let Some(rest) = line.strip_prefix("download:") {
        rest
    } else if line.starts_with('{') {
        line
    } else {
        return None;
    };
    let val = serde_json::from_str::<serde_json::Value>(payload).ok()?;
    let obj = val.as_object()?;
    let has_fields = line.starts_with("download:")
        || obj.contains_key("downloaded_bytes")
        || obj.contains_key("_percent_str")
        || obj.contains_key("status");
    if !has_fields {
        return None;
    }
    let total_f = obj
        .get("total_bytes")
        .and_then(|v| v.as_f64())
        .or_else(|| obj.get("total_bytes_estimate").and_then(|v| v.as_f64()));
    let downloaded_f = obj.get("downloaded_bytes").and_then(|v| v.as_f64());
    let pct = match (total_f, downloaded_f) {
        (Some(t), Some(d)) if t > 0.0 => (d / t * 100.0).clamp(0.0, 100.0),
        _ => obj
            .get("_percent_str")
            .and_then(|v| v.as_str())
            .and_then(|s| s.trim().trim_end_matches('%').parse::<f64>().ok())
            .unwrap_or(0.0)
            .clamp(0.0, 100.0),
    };
    let speed = obj
        .get("_speed_str")
        .and_then(|v| v.as_str())
        .unwrap_or("")
        .trim()
        .to_string();
    let eta = obj
        .get("_eta_str")
        .and_then(|v| v.as_str())
        .unwrap_or("")
        .trim()
        .to_string();
    let status = obj
        .get("status")
        .and_then(|v| v.as_str())
        .unwrap_or("downloading")
        .to_string();
    Some(ParsedProgress {
        percent: pct,
        speed,
        eta,
        status,
        downloaded_bytes: downloaded_f.filter(|v| *v >= 0.0).map(|v| v as u64),
        total_bytes: total_f.filter(|v| *v > 0.0).map(|v| v as u64),
    })
}

pub async fn fetch_metadata(
    url: String,
    playlist: bool,
    cfg: AppConfig,
) -> Result<MediaMetadata, String> {
    let ytdlp = tool_path("yt-dlp");
    if !ytdlp.is_file() {
        return Err(format!(
            "{} not found. Open Settings -> Engine to install or update.",
            exe_name("yt-dlp")
        ));
    }
    let deno = tool_path("deno");

    let mut last_detail = String::new();
    let mut impersonate_used = false;
    let try_modes: &[bool] = if cfg.impersonate_mode == "auto" {
        &[false, true]
    } else {
        &[false]
    };

    for &imp in try_modes {
        let args = build_metadata_args(&url, &cfg, &deno, imp, playlist);
        let mut cmd = Command::new(&ytdlp);
        cmd.args(&args)
            .stdout(Stdio::piped())
            .stderr(Stdio::piped());
        #[cfg(windows)]
        cmd.creation_flags(CREATE_NO_WINDOW);

        let output = tokio::time::timeout(Duration::from_secs(120), cmd.output())
            .await
            .map_err(|_| "Timed out fetching details.".to_string())?
            .map_err(|e| format!("Failed launching yt-dlp: {e}"))?;

        let stdout = String::from_utf8_lossy(&output.stdout).to_string();
        let stderr = String::from_utf8_lossy(&output.stderr).to_string();

        if output.status.success() {
            let info = parse_metadata_json(&stdout)?;
            let is_pl = matches!(
                info.get("_type").and_then(|v| v.as_str()),
                Some("playlist" | "multi_video")
            );
            let pl_count = info
                .get("playlist_count")
                .and_then(|v| v.as_u64())
                .or_else(|| {
                    info.get("entries")
                        .and_then(|v| v.as_array())
                        .map(|a| a.len() as u64)
                });
            let formats = info.get("formats").and_then(|v| v.as_array());

            let mut height_set = BTreeSet::new();
            let mut vcodec_set = BTreeSet::new();
            let mut acodec_set = BTreeSet::new();
            let mut best_size: Option<u64> = info
                .get("filesize")
                .or_else(|| info.get("filesize_approx"))
                .and_then(|v| v.as_u64());

            if let Some(arr) = formats {
                for f in arr {
                    if let Some(h) = f.get("height").and_then(|v| v.as_u64()).filter(|&h| h >= 240) {
                        height_set.insert(h);
                    }
                    if let Some(vc) = f
                        .get("vcodec")
                        .and_then(|v| v.as_str())
                        .filter(|s| *s != "none")
                        .and_then(short_codec_name)
                    {
                        vcodec_set.insert(vc.to_string());
                    }
                    if let Some(ac) = f
                        .get("acodec")
                        .and_then(|v| v.as_str())
                        .filter(|s| *s != "none")
                        .and_then(short_codec_name)
                    {
                        acodec_set.insert(ac.to_string());
                    }
                    if let Some(sz) = f
                        .get("filesize")
                        .or_else(|| f.get("filesize_approx"))
                        .and_then(|v| v.as_u64())
                    {
                        best_size = Some(best_size.map_or(sz, |cur| cur.max(sz)));
                    }
                }
            }
            if height_set.is_empty() {
                if let Some(h) = info.get("height").and_then(|v| v.as_u64()) {
                    height_set.insert(h);
                }
            }
            let mut available_heights: Vec<u64> = height_set.into_iter().collect();
            available_heights.sort_by(|a, b| b.cmp(a));
            let max_h = available_heights.first().copied();

            let has_vid = formats
                .map(|arr| {
                    arr.is_empty()
                        || arr.iter().any(|f| {
                            !matches!(
                                f.get("vcodec").and_then(|v| v.as_str()),
                                None | Some("none")
                            )
                        })
                })
                .unwrap_or(true);

            return Ok(MediaMetadata {
                title: info
                    .get("title")
                    .and_then(|v| v.as_str())
                    .unwrap_or("Untitled")
                    .to_string(),
                uploader: info
                    .get("uploader")
                    .or_else(|| info.get("channel"))
                    .and_then(|v| v.as_str())
                    .unwrap_or("Unknown")
                    .to_string(),
                duration: info.get("duration").and_then(|v| v.as_f64()),
                thumbnail: info
                    .get("thumbnail")
                    .and_then(|v| v.as_str())
                    .map(String::from),
                webpage_url: info
                    .get("webpage_url")
                    .and_then(|v| v.as_str())
                    .unwrap_or(&url)
                    .to_string(),
                extractor: info
                    .get("extractor")
                    .and_then(|v| v.as_str())
                    .unwrap_or("")
                    .to_string(),
                is_playlist: is_pl,
                playlist_count: pl_count,
                max_height: max_h,
                available_heights,
                vcodecs: vcodec_set.into_iter().collect(),
                acodecs: acodec_set.into_iter().collect(),
                filesize_approx: best_size,
                has_video: has_vid,
                impersonate_recommended: impersonate_used,
            });
        }

        last_detail = if !stderr.trim().is_empty() {
            stderr
        } else {
            stdout
        };
        if !blocked_regex().is_match(&last_detail) || cfg.impersonate_mode != "auto" {
            break;
        }
        impersonate_used = true;
    }

    let summary = summarize_ytdlp_error(&last_detail);
    let safe_detail = redact_diagnostics(&last_detail);
    Err(if safe_detail.trim().is_empty() {
        summary
    } else {
        format!("{summary}\n\n{safe_detail}")
    })
}

#[allow(clippy::too_many_arguments)]
pub async fn run_download_job(
    app: AppHandle,
    id: String,
    url: String,
    format: String,
    output_dir: String,
    template: String,
    title: String,
    site: String,
    cfg: AppConfig,
    options: DownloadOptions,
    history_lock: Arc<Mutex<Vec<HistoryEntry>>>,
) {
    let ytdlp = tool_path("yt-dlp");
    if !ytdlp.is_file() {
        let _ = app.emit(
            "download-error",
            ErrorEvent {
                id,
                summary: format!(
                    "{} not found. Open Settings -> Engine to install.",
                    exe_name("yt-dlp")
                ),
                details: String::new(),
            },
        );
        return;
    }
    if let Err(e) = std::fs::create_dir_all(&output_dir) {
        let _ = app.emit(
            "download-error",
            ErrorEvent {
                id,
                summary: format!("Cannot create folder: {e}"),
                details: e.to_string(),
            },
        );
        return;
    }

    let ffmpeg_dir = tool_path("ffmpeg")
        .parent()
        .map(|p| p.to_path_buf())
        .unwrap_or_else(crate::paths::exe_dir);
    let deno = tool_path("deno");
    let manager = app.state::<DownloadManager>();

    let cancelled = Arc::new(AtomicBool::new(false));
    let paused = Arc::new(AtomicBool::new(false));
    let mut impersonate_retry = false;
    let mut last_isleit_push = Instant::now() - Duration::from_secs(2);

    loop {
        let args = build_download_args(
            &url,
            &format,
            &output_dir,
            &template,
            &cfg,
            &options,
            &ffmpeg_dir,
            &deno,
            impersonate_retry,
        );

        let mut cmd = Command::new(&ytdlp);
        cmd.args(&args)
            .stdout(Stdio::piped())
            .stderr(Stdio::piped());
        #[cfg(windows)]
        cmd.creation_flags(CREATE_NO_WINDOW);
        #[cfg(unix)]
        unsafe {
            cmd.pre_exec(|| {
                libc::setpgid(0, 0);
                Ok(())
            });
        }

        let mut child = match cmd.spawn() {
            Ok(c) => c,
            Err(e) => {
                let _ = app.emit(
                    "download-error",
                    ErrorEvent {
                        id,
                        summary: format!("Failed starting yt-dlp: {e}"),
                        details: e.to_string(),
                    },
                );
                return;
            }
        };

        #[cfg(windows)]
        let job_obj = {
            let j = job::Job::new();
            if let (Some(ref jb), Some(raw)) = (&j, child.raw_handle()) {
                jb.assign_raw(raw);
            }
            j
        };
        #[cfg(unix)]
        let child_pid = child.id();

        let active_now = {
            let mut active = manager.active.lock().unwrap();
            active.insert(
                id.clone(),
                ActiveJob {
                    cancelled: cancelled.clone(),
                    paused: paused.clone(),
                    #[cfg(windows)]
                    job: job_obj,
                    #[cfg(unix)]
                    pid: child_pid,
                },
            );
            active.len()
        };

        if cfg.isleit_enabled {
            isleit::push_progress(title.clone(), 0.0, String::new(), String::new(), active_now);
        }

        let stdout = child.stdout.take();
        let stderr = child.stderr.take();

        let stderr_handle = tokio::spawn(async move {
            let mut lines = Vec::new();
            if let Some(err) = stderr {
                let mut reader = BufReader::new(err).lines();
                while let Ok(Some(line)) = reader.next_line().await {
                    lines.push(line);
                }
            }
            lines.join("\n")
        });

        let mut files: Vec<String> = Vec::new();
        let mut last_error: Option<String> = None;

        if let Some(out) = stdout {
            let mut reader = BufReader::new(out).lines();
            while let Ok(Some(raw_line)) = reader.next_line().await {
                if cancelled.load(Ordering::SeqCst) || paused.load(Ordering::SeqCst) {
                    break;
                }
                let line = raw_line.trim();
                if line.is_empty() {
                    continue;
                }
                if let Some(prog) = parse_progress_json(line) {
                    if cfg.isleit_enabled && last_isleit_push.elapsed() >= Duration::from_millis(400)
                    {
                        last_isleit_push = Instant::now();
                        isleit::push_progress(
                            title.clone(),
                            prog.percent,
                            prog.speed.clone(),
                            prog.eta.clone(),
                            manager.active_count(),
                        );
                    }
                    let _ = app.emit(
                        "download-progress",
                        ProgressEvent {
                            id: id.clone(),
                            percent: prog.percent,
                            speed: prog.speed,
                            eta: prog.eta,
                            status: prog.status,
                            downloaded_bytes: prog.downloaded_bytes,
                            total_bytes: prog.total_bytes,
                        },
                    );
                    continue;
                }
                if line.starts_with("ERROR:") {
                    last_error = Some(summarize_ytdlp_error(line));
                } else if line.contains("[Merger]")
                    || line.contains("[ExtractAudio]")
                    || line.contains("[VideoRemuxer]")
                    || line.contains("[EmbedThumbnail]")
                {
                    let _ = app.emit(
                        "download-progress",
                        ProgressEvent {
                            id: id.clone(),
                            percent: 100.0,
                            speed: String::new(),
                            eta: String::new(),
                            status: "processing".into(),
                            downloaded_bytes: None,
                            total_bytes: None,
                        },
                    );
                }
                if let Some(caps) = item_regex().captures(line) {
                    if let (Ok(idx), Ok(tot)) = (caps[1].parse::<u64>(), caps[2].parse::<u64>()) {
                        let _ = app.emit(
                            "download-item",
                            ItemEvent {
                                id: id.clone(),
                                index: idx,
                                total: tot,
                            },
                        );
                    }
                }
                if let Some(path) = parse_output_filepath(line) {
                    let ext = Path::new(&path)
                        .extension()
                        .and_then(|e| e.to_str())
                        .map(|e| format!(".{}", e.to_lowercase()))
                        .unwrap_or_default();
                    if !SIDE_EXTS.contains(&ext.as_str()) {
                        let stem_new = path_stem(&path);
                        if let Some(last) = files.last_mut() {
                            if path_stem(last) == stem_new {
                                *last = path;
                                continue;
                            }
                        }
                        files.push(path);
                    }
                }
            }
        }

        let status = child.wait().await;
        let stderr_text = stderr_handle.await.unwrap_or_default();
        let remaining_active = {
            let mut active = manager.active.lock().unwrap();
            active.remove(&id);
            active.len()
        };

        if paused.load(Ordering::SeqCst) {
            if cfg.isleit_enabled && remaining_active == 0 {
                std::thread::spawn(isleit::clear_all);
            }
            let _ = app.emit("download-paused", PausedEvent { id });
            return;
        }

        if cancelled.load(Ordering::SeqCst) {
            if cfg.isleit_enabled && remaining_active == 0 {
                std::thread::spawn(isleit::clear_all);
            }
            let _ = app.emit("download-cancelled", CancelledEvent { id });
            return;
        }

        let success = status.as_ref().is_ok_and(|s| s.success());
        if !success
            && cfg.impersonate_mode == "auto"
            && !impersonate_retry
            && !options.impersonate.unwrap_or(false)
            && blocked_regex().is_match(&stderr_text)
        {
            impersonate_retry = true;
            continue;
        }

        if !success {
            let summary = if !stderr_text.trim().is_empty() {
                summarize_ytdlp_error(&stderr_text)
            } else {
                last_error.unwrap_or_else(|| {
                    format!(
                        "yt-dlp exited with code {}",
                        status.ok().and_then(|s| s.code()).unwrap_or(-1)
                    )
                })
            };
            let details = redact_diagnostics(&if stderr_text.trim().is_empty() {
                summary.clone()
            } else {
                format!("{summary}\n\n{stderr_text}")
            });
            if cfg.isleit_enabled {
                isleit::notify_error(title.clone(), remaining_active);
            }
            let _ = app.emit(
                "download-error",
                ErrorEvent {
                    id,
                    summary,
                    details,
                },
            );
            return;
        }

        let is_playlist = options.playlist.unwrap_or(cfg.allow_playlist);
        let filepath = if is_playlist && files.len() > 1 {
            files
                .last()
                .and_then(|p| Path::new(p).parent())
                .map(|p| p.to_string_lossy().to_string())
        } else {
            files.last().cloned()
        };

        let resolved_title = if let Some(ref fp) = filepath {
            let stem = Path::new(fp)
                .file_stem()
                .and_then(|s| s.to_str())
                .unwrap_or(&title);
            if title == url || title.is_empty() {
                stem.to_string()
            } else {
                title.clone()
            }
        } else {
            title.clone()
        };

        let filesize = filepath
            .as_deref()
            .and_then(|p| std::fs::metadata(p).ok())
            .filter(|m| m.is_file())
            .map(|m| m.len())
            .unwrap_or(0);

        let entry = HistoryEntry {
            title: resolved_title.clone(),
            url,
            format,
            filepath: filepath.clone(),
            filesize,
            date: Local::now().format("%Y-%m-%dT%H:%M:%S").to_string(),
            site,
        };

        {
            let mut list = history_lock.lock().unwrap();
            list.insert(0, entry.clone());
            let _ = save_history(&list);
        }

        if cfg.isleit_enabled {
            isleit::notify_complete(resolved_title.clone(), remaining_active);
        }

        let _ = app.emit(
            "download-complete",
            CompleteEvent {
                id,
                filepath,
                title: resolved_title,
                filesize,
                entry,
            },
        );
        return;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_legacy_and_structured_formats() {
        assert_eq!(
            parse_format("best"),
            ParsedFormat::Video {
                quality: "best".into(),
                container: "mp4".into()
            }
        );
        assert_eq!(
            parse_format("video:2160p:mkv"),
            ParsedFormat::Video {
                quality: "2160p".into(),
                container: "mkv".into()
            }
        );
        assert_eq!(
            parse_format("audio:flac"),
            ParsedFormat::Audio("flac".into())
        );
    }

    #[test]
    fn builds_valid_download_sections_for_trim_clipping() {
        assert_eq!(build_download_section(None, None), None);
        assert_eq!(
            build_download_section(Some("00:15"), Some("01:45")).as_deref(),
            Some("*00:15-01:45")
        );
        assert_eq!(
            build_download_section(Some("01:02:03"), None).as_deref(),
            Some("*01:02:03-inf")
        );
        assert_eq!(
            build_download_section(None, Some("00:30")).as_deref(),
            Some("*0:00-00:30")
        );
        assert_eq!(build_download_section(Some("invalid"), Some("01:00")), None);
    }

    #[test]
    fn parses_all_output_filepath_variants() {
        assert_eq!(
            parse_output_filepath("[download] Destination: D:\\Videos\\clip.webm").as_deref(),
            Some("D:\\Videos\\clip.webm")
        );
        assert_eq!(
            parse_output_filepath("[Merger] Merging formats into \"D:\\Videos\\clip.mp4\"")
                .as_deref(),
            Some("D:\\Videos\\clip.mp4")
        );
        assert_eq!(
            parse_output_filepath("[download] D:\\Videos\\clip.mp4 has already been downloaded")
                .as_deref(),
            Some("D:\\Videos\\clip.mp4")
        );
        assert_eq!(
            parse_output_filepath(
                "[MoveFiles] Moving file \"D:\\a.tmp\" to \"D:\\Videos\\clip.mp4\""
            )
            .as_deref(),
            Some("D:\\Videos\\clip.mp4")
        );
    }

    #[test]
    fn stem_deduplicates_compound_formats_and_temp() {
        assert_eq!(path_stem("D:\\out\\clip.f313+140.mp4"), "D:\\out\\clip");
        assert_eq!(path_stem("D:\\out\\clip.temp.mp4"), "D:\\out\\clip");
        assert_eq!(path_stem("D:\\out\\clip.mp4"), "D:\\out\\clip");
    }

    #[test]
    fn parses_both_prefixed_and_raw_progress_json_with_bytes() {
        let p1 = parse_progress_json(r#"download:{"downloaded_bytes":250,"total_bytes":1000,"_speed_str":"1MiB/s","_eta_str":"00:02","status":"downloading"}"#).unwrap();
        assert_eq!(p1.percent, 25.0);
        assert_eq!(p1.downloaded_bytes, Some(250));
        assert_eq!(p1.total_bytes, Some(1000));
        let p2 = parse_progress_json(r#"{"downloaded_bytes":500,"total_bytes_estimate":1000,"_speed_str":"2MiB/s","_eta_str":"00:01","status":"downloading"}"#).unwrap();
        assert_eq!(p2.percent, 50.0);
    }

    #[test]
    fn download_args_include_full_capabilities_and_trim() {
        let cfg = AppConfig {
            proxy: "http://127.0.0.1:8080".into(),
            rate_limit: "5M".into(),
            sponsorblock_remove: true,
            extra_args: "--no-mtime".into(),
            ..AppConfig::default()
        };
        let opts = DownloadOptions {
            trim_start: Some("00:10".into()),
            trim_end: Some("01:20".into()),
            ..DownloadOptions::default()
        };
        let args = build_download_args(
            "https://youtube.com/watch?v=abc",
            "video:1080p:mp4",
            "D:\\Out",
            "%(title)s.%(ext)s",
            &cfg,
            &opts,
            Path::new("D:\\Tools"),
            Path::new("D:\\Tools\\deno.exe"),
            false,
        );
        assert!(args.contains(&"--continue".to_string()));
        assert!(args.contains(&"--download-sections".to_string()));
        assert!(args.contains(&"*00:10-01:20".to_string()));
        assert!(args.contains(&"--force-keyframes-at-cuts".to_string()));
        assert!(args.contains(&"--remote-components".to_string()));
        assert!(args.contains(&"--geo-bypass".to_string()));
        assert!(args.contains(&"--proxy".to_string()));
        assert!(args.contains(&"--limit-rate".to_string()));
        assert!(args.contains(&"--sponsorblock-remove".to_string()));
        assert!(args.contains(&"--embed-thumbnail".to_string()));
        assert!(args.contains(&"--no-mtime".to_string()));
    }

    #[test]
    fn redacts_tokens_and_query_strings() {
        let raw = "https://user:pass@example.com/v?token=secret\nCookie: abc=123";
        let clean = redact_diagnostics(raw);
        assert!(!clean.contains("pass"));
        assert!(!clean.contains("secret"));
        assert!(!clean.contains("abc=123"));
    }
}
