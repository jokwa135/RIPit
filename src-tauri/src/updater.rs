use serde::Serialize;
use std::io::Read;
use std::process::Command;

use crate::config::APP_VERSION;
use crate::paths::{bin_dir, exe_name, tool_path};

#[cfg(windows)]
use std::os::windows::process::CommandExt;
#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x0800_0000;

#[derive(Debug, Clone, Serialize)]
pub struct EnvDiagnostics {
    pub ytdlp_path: String,
    pub ytdlp_exists: bool,
    pub ytdlp_version: String,
    pub deno_path: String,
    pub deno_exists: bool,
    pub deno_version: String,
    pub ffmpeg_dir: String,
    pub ffmpeg_exists: bool,
    pub ffmpeg_version: String,
    pub ffprobe_exists: bool,
    pub ffprobe_version: String,
}

#[derive(Debug, Clone, Serialize)]
pub struct UpdateCheckResult {
    pub current: String,
    pub latest: String,
    pub update_available: bool,
    pub channel: String,
}

#[derive(Debug, Clone, Serialize)]
pub struct UpdateResult {
    pub ok: bool,
    pub version: String,
    pub path: String,
    pub message: String,
}

fn user_agent() -> String {
    format!("RIPit/{APP_VERSION}")
}

fn run_version(path: &std::path::Path, flag: &str) -> String {
    if !path.is_file() {
        return "not found".into();
    }
    let mut cmd = Command::new(path);
    cmd.arg(flag);
    #[cfg(windows)]
    cmd.creation_flags(CREATE_NO_WINDOW);
    match cmd.output() {
        Ok(out) => {
            let text = String::from_utf8_lossy(&out.stdout);
            text.lines()
                .next()
                .map(str::trim)
                .filter(|s| !s.is_empty())
                .unwrap_or("unknown")
                .to_string()
        }
        Err(e) => format!("error: {e}"),
    }
}

pub fn diagnose_env() -> EnvDiagnostics {
    let ytdlp = tool_path("yt-dlp");
    let deno = tool_path("deno");
    let ffmpeg = tool_path("ffmpeg");
    let ffprobe = tool_path("ffprobe");
    let ffmpeg_dir = ffmpeg
        .parent()
        .map(|p| p.to_string_lossy().to_string())
        .unwrap_or_default();

    let deno_raw = run_version(&deno, "--version");
    let deno_version = deno_raw
        .strip_prefix("deno ")
        .and_then(|s| s.split_whitespace().next())
        .unwrap_or(&deno_raw)
        .to_string();

    let ff_raw = run_version(&ffmpeg, "-version");
    let ffmpeg_version = ff_raw
        .strip_prefix("ffmpeg version ")
        .and_then(|s| s.split(&[' ', '-'][..]).next())
        .unwrap_or(&ff_raw)
        .to_string();

    let fp_raw = run_version(&ffprobe, "-version");
    let ffprobe_version = fp_raw
        .strip_prefix("ffprobe version ")
        .and_then(|s| s.split(&[' ', '-'][..]).next())
        .unwrap_or(&fp_raw)
        .to_string();

    EnvDiagnostics {
        ytdlp_path: ytdlp.to_string_lossy().to_string(),
        ytdlp_exists: ytdlp.is_file(),
        ytdlp_version: run_version(&ytdlp, "--version"),
        deno_path: deno.to_string_lossy().to_string(),
        deno_exists: deno.is_file(),
        deno_version,
        ffmpeg_dir,
        ffmpeg_exists: ffmpeg.is_file(),
        ffmpeg_version,
        ffprobe_exists: ffprobe.is_file(),
        ffprobe_version,
    }
}

fn parse_ver_nums(text: &str) -> Vec<u64> {
    let mut nums = Vec::new();
    let mut cur = String::new();
    for ch in text.chars() {
        if ch.is_ascii_digit() {
            cur.push(ch);
        } else if !cur.is_empty() {
            if let Ok(n) = cur.parse::<u64>() {
                nums.push(n);
            }
            cur.clear();
        }
    }
    if !cur.is_empty() {
        if let Ok(n) = cur.parse::<u64>() {
            nums.push(n);
        }
    }
    nums
}

fn ytdlp_release_asset_name() -> &'static str {
    #[cfg(windows)]
    {
        "yt-dlp.exe"
    }
    #[cfg(target_os = "macos")]
    {
        "yt-dlp_macos"
    }
    #[cfg(all(unix, not(target_os = "macos")))]
    {
        "yt-dlp_linux"
    }
}

pub fn check_ytdlp_update(channel: &str) -> Result<UpdateCheckResult, String> {
    let ch = if channel == "nightly" {
        "nightly"
    } else {
        "stable"
    };
    let repo = if ch == "nightly" {
        "yt-dlp/yt-dlp-nightly-builds"
    } else {
        "yt-dlp/yt-dlp"
    };
    let current = run_version(&tool_path("yt-dlp"), "--version");
    let url = format!("https://api.github.com/repos/{repo}/releases/latest");
    let resp = ureq::get(&url)
        .set("Accept", "application/vnd.github+json")
        .set("User-Agent", &user_agent())
        .timeout(std::time::Duration::from_secs(12))
        .call()
        .map_err(|e| format!("Failed checking GitHub releases: {e}"))?;
    let json: serde_json::Value = resp
        .into_json()
        .map_err(|e| format!("Invalid GitHub response: {e}"))?;
    let latest = json
        .get("tag_name")
        .and_then(|v| v.as_str())
        .unwrap_or("")
        .to_string();
    let update_available =
        !latest.is_empty() && (current == "not found" || parse_ver_nums(&latest) > parse_ver_nums(&current));
    Ok(UpdateCheckResult {
        current,
        latest,
        update_available,
        channel: ch.to_string(),
    })
}

fn download_fresh_ytdlp(channel: &str, target: &std::path::Path) -> Result<String, String> {
    let repo = if channel == "nightly" {
        "yt-dlp/yt-dlp-nightly-builds"
    } else {
        "yt-dlp/yt-dlp"
    };
    let asset = ytdlp_release_asset_name();
    let download_url = format!("https://github.com/{repo}/releases/latest/download/{asset}");
    let resp = ureq::get(&download_url)
        .set("User-Agent", &user_agent())
        .timeout(std::time::Duration::from_secs(90))
        .call()
        .map_err(|e| format!("Failed downloading yt-dlp: {e}"))?;

    let mut bytes = Vec::new();
    resp.into_reader()
        .read_to_end(&mut bytes)
        .map_err(|e| format!("Failed reading yt-dlp download: {e}"))?;

    let tmp = target.with_extension("dl.tmp");
    std::fs::write(&tmp, &bytes).map_err(|e| format!("Failed writing yt-dlp: {e}"))?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let _ = std::fs::set_permissions(&tmp, std::fs::Permissions::from_mode(0o755));
    }
    std::fs::rename(&tmp, target).map_err(|e| format!("Failed installing yt-dlp: {e}"))?;
    Ok(run_version(target, "--version"))
}

pub fn update_ytdlp(channel: &str) -> UpdateResult {
    let ch = if channel == "nightly" {
        "nightly"
    } else {
        "stable"
    };
    let current = tool_path("yt-dlp");
    let target = bin_dir().join(exe_name("yt-dlp"));

    if let Some(parent) = target.parent() {
        if let Err(e) = std::fs::create_dir_all(parent) {
            return UpdateResult {
                ok: false,
                version: String::new(),
                path: target.to_string_lossy().to_string(),
                message: format!("Could not create bin directory: {e}"),
            };
        }
    }

    if !target.is_file() {
        if !current.is_file() {
            return match download_fresh_ytdlp(ch, &target) {
                Ok(version) => UpdateResult {
                    ok: true,
                    version: version.clone(),
                    path: target.to_string_lossy().to_string(),
                    message: format!("Installed yt-dlp {version} ({ch})."),
                },
                Err(msg) => UpdateResult {
                    ok: false,
                    version: String::new(),
                    path: target.to_string_lossy().to_string(),
                    message: msg,
                },
            };
        }
        if let Err(e) = std::fs::copy(&current, &target) {
            return UpdateResult {
                ok: false,
                version: String::new(),
                path: target.to_string_lossy().to_string(),
                message: format!("Failed preparing writable yt-dlp copy: {e}"),
            };
        }
    }

    let mut cmd = Command::new(&target);
    cmd.args(["--update-to", ch]);
    #[cfg(windows)]
    cmd.creation_flags(CREATE_NO_WINDOW);

    match cmd.output() {
        Ok(out) => {
            let stdout = String::from_utf8_lossy(&out.stdout).to_string();
            let stderr = String::from_utf8_lossy(&out.stderr).to_string();
            let combined = format!("{stdout}\n{stderr}").trim().to_string();
            let version = run_version(&target, "--version");
            if out.status.success() && !version.is_empty() && version != "not found" {
                UpdateResult {
                    ok: true,
                    version: version.clone(),
                    path: target.to_string_lossy().to_string(),
                    message: if combined.is_empty() {
                        format!("yt-dlp {version} ({ch})")
                    } else {
                        combined
                    },
                }
            } else {
                UpdateResult {
                    ok: false,
                    version,
                    path: target.to_string_lossy().to_string(),
                    message: if combined.is_empty() {
                        "yt-dlp update failed.".into()
                    } else {
                        combined
                    },
                }
            }
        }
        Err(e) => UpdateResult {
            ok: false,
            version: String::new(),
            path: target.to_string_lossy().to_string(),
            message: format!("Failed running yt-dlp updater: {e}"),
        },
    }
}
