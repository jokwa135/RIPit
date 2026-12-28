//! Optional live integration bridge to ISLEit (Dynamic Island companion).
//!
//! Communicates over ISLEit's local loopback JSON-RPC 2.0 server (`rpc.json`)
//! with a 250ms timeout on background threads. Completely non-blocking and silent
//! when ISLEit is not installed or not running.

use std::io::Write;
use std::net::{SocketAddr, TcpStream};
use std::path::PathBuf;
use std::time::Duration;

use serde_json::{json, Value};

pub const PLUGIN_ID: &str = "ripit";
pub const PLUGIN_NAME: &str = "RIPit";
pub const DEFAULT_ACCENT: &str = "#E05A5A";

fn candidate_rpc_files() -> Vec<PathBuf> {
    let mut out = Vec::new();
    if let Ok(custom) = std::env::var("ISLEIT_DATA_DIR") {
        let t = custom.trim();
        if !t.is_empty() {
            out.push(PathBuf::from(t).join("rpc.json"));
        }
    }
    #[cfg(windows)]
    if let Some(local) = std::env::var_os("LOCALAPPDATA") {
        let base = PathBuf::from(local);
        out.push(base.join("ISLEit").join("rpc.json"));
        out.push(base.join("isleit").join("rpc.json"));
        out.push(base.join("rustyfiles").join("isleit").join("rpc.json"));
    }
    #[cfg(target_os = "macos")]
    if let Some(home) = std::env::var_os("HOME") {
        out.push(
            PathBuf::from(home)
                .join("Library")
                .join("Application Support")
                .join("isleit")
                .join("rpc.json"),
        );
    }
    #[cfg(all(unix, not(target_os = "macos")))]
    if let Some(home) = std::env::var_os("HOME") {
        out.push(PathBuf::from(home).join(".local").join("share").join("isleit").join("rpc.json"));
    }
    out
}

pub fn find_isleit_rpc() -> Option<(u16, String)> {
    for path in candidate_rpc_files() {
        let Ok(bytes) = std::fs::read(&path) else {
            continue;
        };
        let Ok(v) = serde_json::from_slice::<Value>(&bytes) else {
            continue;
        };
        let Some(port) = v
            .get("port")
            .and_then(Value::as_u64)
            .and_then(|p| u16::try_from(p).ok())
        else {
            continue;
        };
        let Some(token) = v.get("token").and_then(Value::as_str) else {
            continue;
        };
        return Some((port, token.to_string()));
    }
    None
}

pub fn send_rpc_sync(port: u16, token: &str, method: &str, mut params: Value) -> bool {
    if let Some(obj) = params.as_object_mut() {
        obj.insert("token".into(), json!(token));
    } else {
        params = json!({ "token": token });
    }
    let body = json!({
        "jsonrpc": "2.0",
        "id": 1,
        "method": method,
        "params": params,
    })
    .to_string();

    let addr = SocketAddr::from(([127, 0, 0, 1], port));
    let Ok(mut stream) = TcpStream::connect_timeout(&addr, Duration::from_millis(250)) else {
        return false;
    };
    let _ = stream.set_write_timeout(Some(Duration::from_millis(250)));
    let _ = stream.set_read_timeout(Some(Duration::from_millis(250)));
    let req = format!(
        "POST / HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
        body.len()
    );
    stream.write_all(req.as_bytes()).is_ok()
}

fn current_exe_cmd() -> String {
    std::env::current_exe()
        .ok()
        .map(|p| p.to_string_lossy().into_owned())
        .unwrap_or_default()
}

fn truncate_label(text: &str, max_chars: usize) -> String {
    let trimmed = text.trim();
    if trimmed.chars().count() <= max_chars {
        return trimmed.to_string();
    }
    let mut out: String = trimmed.chars().take(max_chars.saturating_sub(1)).collect();
    out.push('…');
    out
}

/// Checks whether ISLEit's RPC server is currently reachable.
pub fn is_available() -> bool {
    let Some((port, _)) = find_isleit_rpc() else {
        return false;
    };
    let addr = SocketAddr::from(([127, 0, 0, 1], port));
    TcpStream::connect_timeout(&addr, Duration::from_millis(150)).is_ok()
}

/// Writes the drop-in plugin manifest into `%LOCALAPPDATA%\ISLEit\plugins\ripit.json`
/// (when an ISLEit directory is present) and registers RIPit via JSON-RPC.
pub fn register_plugin(accent: Option<&str>) {
    let accent_hex = accent.unwrap_or(DEFAULT_ACCENT).to_string();
    let cmd = current_exe_cmd();

    std::thread::spawn(move || {
        write_plugin_manifest(&cmd, &accent_hex);

        let Some((port, token)) = find_isleit_rpc() else {
            return;
        };
        let _ = send_rpc_sync(
            port,
            &token,
            "isleit.registerPlugin",
            json!({
                "id": PLUGIN_ID,
                "name": PLUGIN_NAME,
                "accent": accent_hex,
                "command": cmd,
                "enabled": true,
            }),
        );
    });
}

fn write_plugin_manifest(command: &str, accent: &str) {
    #[cfg(windows)]
    if let Some(local) = std::env::var_os("LOCALAPPDATA") {
        let base = PathBuf::from(local);
        let isleit_dir = if base.join("ISLEit").is_dir() {
            base.join("ISLEit")
        } else if base.join("isleit").is_dir() {
            base.join("isleit")
        } else {
            return;
        };
        let plugins_dir = isleit_dir.join("plugins");
        if std::fs::create_dir_all(&plugins_dir).is_ok() {
            let manifest = json!({
                "id": PLUGIN_ID,
                "name": PLUGIN_NAME,
                "command": command,
                "accent": accent,
                "enabled": true,
            });
            if let Ok(body) = serde_json::to_string_pretty(&manifest) {
                let _ = std::fs::write(plugins_dir.join("ripit.json"), body);
            }
        }
    }
    #[cfg(not(windows))]
    {
        let _ = (command, accent);
    }
}

/// Pushes a live download progress widget and activity update to ISLEit.
pub fn push_progress(title: String, percent: f64, speed: String, eta: String, active_count: usize) {
    let cmd = current_exe_cmd();
    std::thread::spawn(move || {
        let Some((port, token)) = find_isleit_rpc() else {
            return;
        };
        let frac = (percent / 100.0).clamp(0.0, 1.0);
        let pct_int = percent.clamp(0.0, 100.0).round() as u32;
        let value = if !speed.is_empty() {
            format!("{pct_int}% · {speed}")
        } else {
            format!("{pct_int}%")
        };
        let short_title = truncate_label(&title, 34);
        let sub = if active_count > 1 {
            format!("{short_title} (+{})", active_count - 1)
        } else if !eta.is_empty() && eta != "—" {
            format!("{short_title} · {eta}")
        } else {
            short_title.clone()
        };

        let _ = send_rpc_sync(
            port,
            &token,
            "isleit.pushWidget",
            json!({
                "id": PLUGIN_ID,
                "title": PLUGIN_NAME,
                "value": value,
                "sub": sub,
                "badge": format!("{pct_int}%"),
                "progress": frac,
                "accent": DEFAULT_ACCENT,
                "pulse": true,
                "command": cmd,
            }),
        );
        let _ = send_rpc_sync(
            port,
            &token,
            "isleit.activityUpdate",
            json!({
                "id": PLUGIN_ID,
                "label": format!("{PLUGIN_NAME} · {short_title}"),
                "progress": frac,
            }),
        );
    });
}

/// Sends a completion toast to ISLEit and clears the active card if no jobs remain.
pub fn notify_complete(title: String, remaining_active: usize) {
    std::thread::spawn(move || {
        let Some((port, token)) = find_isleit_rpc() else {
            return;
        };
        let _ = send_rpc_sync(
            port,
            &token,
            "isleit.toast",
            json!({
                "title": "Download Complete",
                "value": truncate_label(&title, 42),
                "accent": "#4ADE80",
                "duration_ms": 2600,
            }),
        );
        if remaining_active == 0 {
            clear_with_conn(port, &token);
        }
    });
}

/// Sends a failure toast to ISLEit and clears the active card if no jobs remain.
pub fn notify_error(title: String, remaining_active: usize) {
    std::thread::spawn(move || {
        let Some((port, token)) = find_isleit_rpc() else {
            return;
        };
        let _ = send_rpc_sync(
            port,
            &token,
            "isleit.toast",
            json!({
                "title": "Download Failed",
                "value": truncate_label(&title, 42),
                "accent": "#EF4444",
                "duration_ms": 2800,
            }),
        );
        if remaining_active == 0 {
            clear_with_conn(port, &token);
        }
    });
}

/// Clears ISLEit's RIPit card and live activity synchronously (used on idle or exit).
pub fn clear_all() {
    let Some((port, token)) = find_isleit_rpc() else {
        return;
    };
    clear_with_conn(port, &token);
}

fn clear_with_conn(port: u16, token: &str) {
    let _ = send_rpc_sync(port, token, "isleit.removeWidget", json!({ "id": PLUGIN_ID }));
    let _ = send_rpc_sync(port, token, "isleit.activityClear", json!({ "id": PLUGIN_ID }));
}

/// Sends one or more local file paths to the ISLEit Shelf.
pub fn shelf_add(paths: Vec<String>) -> Result<bool, String> {
    if paths.is_empty() {
        return Ok(false);
    }
    let Some((port, token)) = find_isleit_rpc() else {
        return Err("ISLEit is not running.".into());
    };
    let ok = send_rpc_sync(port, &token, "isleit.shelfAdd", json!({ "paths": paths }));
    if ok {
        Ok(true)
    } else {
        Err("Could not reach ISLEit.".into())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Read;
    use std::net::TcpListener;
    use std::sync::{Arc, Mutex};

    fn spawn_mock_rpc_server(expected_requests: usize) -> (u16, Arc<Mutex<Vec<Value>>>, std::thread::JoinHandle<()>) {
        let listener = TcpListener::bind(("127.0.0.1", 0)).unwrap();
        let port = listener.local_addr().unwrap().port();
        let captured = Arc::new(Mutex::new(Vec::new()));
        let cap_clone = captured.clone();

        let handle = std::thread::spawn(move || {
            for _ in 0..expected_requests {
                let (mut stream, _) = listener.accept().unwrap();
                let _ = stream.set_read_timeout(Some(Duration::from_secs(2)));
                let mut buf = Vec::new();
                let mut tmp = [0u8; 4096];
                while let Ok(n) = stream.read(&mut tmp) {
                    if n == 0 {
                        break;
                    }
                    buf.extend_from_slice(&tmp[..n]);
                    if let Some(pos) = buf.windows(4).position(|w| w == b"\r\n\r\n") {
                        let headers = String::from_utf8_lossy(&buf[..pos]);
                        let content_len = headers
                            .lines()
                            .find_map(|l| {
                                let (k, v) = l.split_once(':')?;
                                if k.eq_ignore_ascii_case("content-length") {
                                    v.trim().parse::<usize>().ok()
                                } else {
                                    None
                                }
                            })
                            .unwrap_or(0);
                        if buf.len() >= pos + 4 + content_len {
                            let body_slice = &buf[pos + 4..pos + 4 + content_len];
                            if let Ok(val) = serde_json::from_slice::<Value>(body_slice) {
                                cap_clone.lock().unwrap().push(val);
                            }
                            break;
                        }
                    }
                }
                let _ = stream.write_all(b"HTTP/1.1 200 OK\r\nContent-Length: 11\r\nConnection: close\r\n\r\n{\"ok\":true}");
            }
        });

        (port, captured, handle)
    }

    #[test]
    fn sends_valid_jsonrpc_requests_to_mock_listener() {
        let (port, captured, handle) = spawn_mock_rpc_server(5);
        let token = "test-secret-token";

        assert!(send_rpc_sync(
            port,
            token,
            "isleit.registerPlugin",
            json!({ "id": PLUGIN_ID, "name": PLUGIN_NAME, "accent": DEFAULT_ACCENT })
        ));
        assert!(send_rpc_sync(
            port,
            token,
            "isleit.pushWidget",
            json!({ "id": PLUGIN_ID, "title": PLUGIN_NAME, "value": "54% · 8.2MiB/s", "progress": 0.54, "pulse": true })
        ));
        assert!(send_rpc_sync(
            port,
            token,
            "isleit.activityUpdate",
            json!({ "id": PLUGIN_ID, "label": "RIPit · Demo", "progress": 0.54 })
        ));
        assert!(send_rpc_sync(
            port,
            token,
            "isleit.shelfAdd",
            json!({ "paths": ["D:\\Videos\\clip.mp4"] })
        ));
        assert!(send_rpc_sync(
            port,
            token,
            "isleit.removeWidget",
            json!({ "id": PLUGIN_ID })
        ));

        handle.join().unwrap();
        let reqs = captured.lock().unwrap();
        assert_eq!(reqs.len(), 5);
        assert_eq!(reqs[0]["jsonrpc"], "2.0");
        assert_eq!(reqs[0]["method"], "isleit.registerPlugin");
        assert_eq!(reqs[0]["params"]["token"], token);
        assert_eq!(reqs[0]["params"]["id"], "ripit");
        assert_eq!(reqs[1]["method"], "isleit.pushWidget");
        assert_eq!(reqs[1]["params"]["pulse"], true);
        assert_eq!(reqs[2]["method"], "isleit.activityUpdate");
        assert_eq!(reqs[3]["method"], "isleit.shelfAdd");
        assert_eq!(reqs[3]["params"]["paths"][0], "D:\\Videos\\clip.mp4");
        assert_eq!(reqs[4]["method"], "isleit.removeWidget");
    }

    #[test]
    fn returns_false_cleanly_when_port_unreachable() {
        let listener = TcpListener::bind(("127.0.0.1", 0)).unwrap();
        let unused_port = listener.local_addr().unwrap().port();
        drop(listener);
        assert!(!send_rpc_sync(
            unused_port,
            "tok",
            "isleit.toast",
            json!({ "title": "RIPit", "value": "Done" })
        ));
    }
}
