#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

fn main() {
    ripit_lib::paths::ensure_webview2_env();
    ripit_lib::run();
}
