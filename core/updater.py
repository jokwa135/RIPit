"""Update checks for yt-dlp and GetRip. Nothing updates without the user's click."""
import json
import os
import re
import shutil
import subprocess
import threading
import urllib.request
from datetime import datetime, timedelta

from core.paths import bin_dir, bundled_root

APP_VERSION = "1.1.0"
YTDLP_REPO = "yt-dlp/yt-dlp"
GETRIP_REPO = "jokwa135/GetRip"
CHECK_INTERVAL = timedelta(hours=24)


def _no_window():
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}


def parse_version(text):
    """'v1.2.0' / '2026.10.26' / '2026.09.27.232945' -> tuple of ints."""
    return tuple(int(part) for part in re.findall(r"\d+", text or ""))


def is_newer(candidate, current):
    return bool(candidate) and parse_version(candidate) > parse_version(current)


def latest_release_tag(repo, timeout=10):
    request = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/releases/latest",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "GetRip"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response).get("tag_name", "")


def tool_version(path):
    try:
        result = subprocess.run([str(path), "--version"], capture_output=True, text=True,
                                timeout=15, **_no_window())
        return result.stdout.strip().splitlines()[0] if result.stdout.strip() else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def check_due(last_check, now=None):
    if not last_check:
        return True
    try:
        return (now or datetime.now()) - datetime.fromisoformat(last_check) >= CHECK_INTERVAL
    except ValueError:
        return True


def check_for_updates(ytdlp_version, fetch=latest_release_tag):
    """Return {'ytdlp': tag or None, 'app': tag or None}; network errors count as 'no update'."""
    found = {"ytdlp": None, "app": None}
    for key, repo, current in (("ytdlp", YTDLP_REPO, ytdlp_version), ("app", GETRIP_REPO, APP_VERSION)):
        try:
            tag = fetch(repo)
        except Exception:
            continue
        if is_newer(tag, current):
            found[key] = tag
    return found


def update_ytdlp(current_path, on_done):
    """Copy yt-dlp into bin/ (first time only), self-update it, then call on_done(ok, version_or_error)."""
    def run():
        target = bin_dir() / "yt-dlp.exe"
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.is_file():
                if not os.path.isfile(str(current_path)):
                    on_done(False, f"yt-dlp not found at {current_path}")
                    return
                shutil.copy2(str(current_path), str(target))
            result = subprocess.run([str(target), "--update-to", "stable"], capture_output=True,
                                    text=True, encoding="utf-8", errors="replace", timeout=300, **_no_window())
            version = tool_version(target)
            output = (result.stdout + "\n" + result.stderr).strip()
            if result.returncode != 0 or not version:
                on_done(False, output or "yt-dlp could not update itself.")
            else:
                on_done(True, version)
        except (OSError, subprocess.TimeoutExpired) as error:
            on_done(False, str(error))

    threading.Thread(target=run, daemon=True).start()


def bundled_ytdlp():
    return bundled_root() / "yt-dlp.exe"
