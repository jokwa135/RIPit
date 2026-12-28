use std::env;
use std::fs;
use std::path::{Path, PathBuf};

/// Platform-appropriate executable filename (appends `.exe` on Windows).
pub fn exe_name(stem: &str) -> String {
    #[cfg(windows)]
    {
        if stem.to_ascii_lowercase().ends_with(".exe") {
            stem.to_string()
        } else {
            format!("{stem}.exe")
        }
    }
    #[cfg(not(windows))]
    {
        stem.strip_suffix(".exe").unwrap_or(stem).to_string()
    }
}

/// Ensure WebView2 finds a fixed runtime and uses a clean user data folder when unset.
pub fn ensure_webview2_env() {
    #[cfg(windows)]
    {
        if !env::var_os("WEBVIEW2_USER_DATA_FOLDER").is_some_and(|v| !v.is_empty()) {
            let wv_dir = app_data_dir().join("webview");
            let _ = fs::create_dir_all(&wv_dir);
            env::set_var("WEBVIEW2_USER_DATA_FOLDER", wv_dir);
        }
        if env::var_os("WEBVIEW2_BROWSER_EXECUTABLE_FOLDER").is_some_and(|v| !v.is_empty()) {
            return;
        }
        let mut candidates: Vec<PathBuf> = Vec::new();
        for root in [r"C:\Program Files", r"C:\Program Files (x86)"] {
            let Ok(entries) = fs::read_dir(root) else {
                continue;
            };
            for entry in entries.flatten() {
                let p = entry.path();
                if let Some(name) = p.file_name().and_then(|n| n.to_str()) {
                    if name.starts_with("Microsoft.WebView2.FixedVersionRuntime")
                        && p.join("msedgewebview2.exe").is_file()
                    {
                        candidates.push(p);
                    }
                }
            }
        }
        candidates.sort();
        if let Some(latest) = candidates.pop() {
            env::set_var("WEBVIEW2_BROWSER_EXECUTABLE_FOLDER", latest);
        }
    }
}

pub fn exe_dir() -> PathBuf {
    env::current_exe()
        .ok()
        .and_then(|p| p.parent().map(|d| d.to_path_buf()))
        .unwrap_or_else(|| env::current_dir().unwrap_or_else(|_| PathBuf::from(".")))
}

fn os_app_data_root() -> PathBuf {
    if let Ok(custom) = env::var("RIPIT_DATA_DIR") {
        let trimmed = custom.trim();
        if !trimmed.is_empty() {
            return PathBuf::from(trimmed);
        }
    }
    #[cfg(windows)]
    if let Some(local) = env::var_os("LOCALAPPDATA") {
        return PathBuf::from(local).join("RIPit");
    }
    #[cfg(target_os = "macos")]
    if let Some(home) = env::var_os("HOME") {
        return PathBuf::from(home)
            .join("Library")
            .join("Application Support")
            .join("RIPit");
    }
    #[cfg(all(unix, not(target_os = "macos")))]
    {
        if let Some(xdg) = env::var_os("XDG_DATA_HOME").filter(|v| !v.is_empty()) {
            return PathBuf::from(xdg).join("ripit");
        }
        if let Some(home) = env::var_os("HOME") {
            return PathBuf::from(home).join(".local").join("share").join("ripit");
        }
    }
    exe_dir().join("ripit")
}

pub fn app_data_dir() -> PathBuf {
    let exe = exe_dir();
    let portable = exe.join("ripit");
    if portable.join("data").is_dir() {
        return portable;
    }
    os_app_data_root()
}

pub fn bin_dir() -> PathBuf {
    app_data_dir().join("bin")
}

pub fn data_dir() -> PathBuf {
    app_data_dir().join("data")
}

pub fn default_download_dir() -> PathBuf {
    if let Some(home) = env::var_os("USERPROFILE").or_else(|| env::var_os("HOME")) {
        let home_path = PathBuf::from(home);
        let downloads = home_path.join("Downloads");
        if downloads.is_dir() {
            return downloads.join("RIPit");
        }
        return home_path.join("RIPit");
    }
    PathBuf::from("RIPit")
}

fn legacy_getrip_data_dirs() -> Vec<PathBuf> {
    let mut dirs = Vec::new();
    #[cfg(windows)]
    if let Some(local) = env::var_os("LOCALAPPDATA") {
        let base = PathBuf::from(local);
        dirs.push(base.join("GetRip").join("data"));
        dirs.push(base.join("GetRip"));
    }
    #[cfg(target_os = "macos")]
    if let Some(home) = env::var_os("HOME") {
        let base = PathBuf::from(home)
            .join("Library")
            .join("Application Support")
            .join("GetRip");
        dirs.push(base.join("data"));
        dirs.push(base);
    }
    #[cfg(all(unix, not(target_os = "macos")))]
    if let Some(home) = env::var_os("HOME") {
        let base = PathBuf::from(home).join(".local").join("share").join("getrip");
        dirs.push(base.join("data"));
        dirs.push(base);
    }
    let exe = exe_dir();
    dirs.push(exe.join("getrip").join("data"));
    dirs
}

/// One-time migration of `config.json` and `history.json` from legacy GetRip into RIPit.
/// Never touches cookies or download directories.
pub fn migrate_legacy_getrip_state() {
    let dest = data_dir();
    let dest_cfg = dest.join("config.json");
    let dest_hist = dest.join("history.json");
    if dest_cfg.is_file() || dest_hist.is_file() {
        return;
    }

    for legacy in legacy_getrip_data_dirs() {
        let src_cfg = legacy.join("config.json");
        let src_hist = legacy.join("history.json");
        if !src_cfg.is_file() && !src_hist.is_file() {
            continue;
        }
        if fs::create_dir_all(&dest).is_err() {
            return;
        }
        if src_cfg.is_file() {
            if let Ok(raw) = fs::read_to_string(&src_cfg) {
                let migrated = raw.replace(
                    "https://github.com/jokwa135/GetRip",
                    "https://github.com/jokwa135/RIPit",
                );
                let _ = fs::write(&dest_cfg, migrated);
            }
        }
        if src_hist.is_file() {
            let _ = fs::copy(&src_hist, &dest_hist);
        }
        break;
    }
}

pub fn tool_path(stem: &str) -> PathBuf {
    let name = exe_name(stem);
    let updated = bin_dir().join(&name);
    if updated.is_file() {
        return updated;
    }
    let exe = exe_dir();
    let sibling = exe.join(&name);
    if sibling.is_file() {
        return sibling;
    }
    let sibling_bin = exe.join("bin").join(&name);
    if sibling_bin.is_file() {
        return sibling_bin;
    }
    // Check ancestors in dev builds (e.g. tools placed beside repo folder).
    for ancestor in exe.ancestors().skip(1).take(5) {
        let candidate = ancestor.join(&name);
        if candidate.is_file() {
            return candidate;
        }
    }
    if let Some(path_var) = env::var_os("PATH") {
        for dir in env::split_paths(&path_var) {
            let candidate = dir.join(&name);
            if candidate.is_file() {
                return candidate;
            }
        }
    }
    Path::new(&exe).join(&name)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn exe_name_matches_platform() {
        #[cfg(windows)]
        {
            assert_eq!(exe_name("yt-dlp"), "yt-dlp.exe");
            assert_eq!(exe_name("yt-dlp.exe"), "yt-dlp.exe");
            assert_eq!(exe_name("ffmpeg"), "ffmpeg.exe");
        }
        #[cfg(not(windows))]
        {
            assert_eq!(exe_name("yt-dlp"), "yt-dlp");
            assert_eq!(exe_name("yt-dlp.exe"), "yt-dlp");
        }
    }
}
