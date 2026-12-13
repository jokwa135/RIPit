use std::env;
use std::path::{Path, PathBuf};

/// Ensure WebView2 finds a fixed runtime and uses a portable user data folder when unset.
pub fn ensure_webview2_env() {
    #[cfg(windows)]
    {
        if !env::var_os("WEBVIEW2_USER_DATA_FOLDER").is_some_and(|v| !v.is_empty()) {
            let wv_dir = app_data_dir().join("webview");
            let _ = std::fs::create_dir_all(&wv_dir);
            env::set_var("WEBVIEW2_USER_DATA_FOLDER", wv_dir);
        }
        if env::var_os("WEBVIEW2_BROWSER_EXECUTABLE_FOLDER").is_some_and(|v| !v.is_empty()) {
            return;
        }
        let mut candidates: Vec<PathBuf> = Vec::new();
        for root in [r"C:\Program Files", r"C:\Program Files (x86)"] {
            let Ok(entries) = std::fs::read_dir(root) else {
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

pub fn app_data_dir() -> PathBuf {
    let exe = exe_dir();
    let local_getrip = exe.join("getrip");
    if local_getrip.join("data").is_dir() || exe.join("yt-dlp.exe").is_file() {
        return local_getrip;
    }
    // In dev/test inside getrip-tauri/src-tauri/target/..., walk up to find sibling getrip/data.
    for ancestor in exe.ancestors() {
        let candidate = ancestor.join("getrip");
        if candidate.join("data").is_dir() {
            return candidate;
        }
    }
    if let Ok(cwd) = env::current_dir() {
        for ancestor in cwd.ancestors() {
            let candidate = ancestor.join("getrip");
            if candidate.join("data").is_dir() {
                return candidate;
            }
        }
    }
    local_getrip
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
            return downloads.join("GetRip");
        }
        return home_path.join("GetRip");
    }
    PathBuf::from("GetRip")
}

pub fn tool_path(name: &str) -> PathBuf {
    let updated = bin_dir().join(name);
    if updated.is_file() {
        return updated;
    }
    let exe = exe_dir();
    let sibling = exe.join(name);
    if sibling.is_file() {
        return sibling;
    }
    if let Some(parent) = app_data_dir().parent() {
        let parent_tool = parent.join(name);
        if parent_tool.is_file() {
            return parent_tool;
        }
    }
    if let Some(path_var) = env::var_os("PATH") {
        for dir in env::split_paths(&path_var) {
            let candidate = dir.join(name);
            if candidate.is_file() {
                return candidate;
            }
        }
    }
    Path::new(&exe).join(name)
}
