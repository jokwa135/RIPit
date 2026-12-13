#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

fn main() {
    getrip_lib::paths::ensure_webview2_env();
    getrip_lib::run();
}
