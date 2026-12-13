import json, os, re, subprocess, threading, urllib.request
from collections import deque
from datetime import datetime

from core.paths import bundled_root, tool_path

_ROOT = bundled_root()

VIDEO_QUALITIES = ["best", "2160p", "1440p", "1080p", "720p", "480p", "360p"]
AUDIO_FORMATS = ["mp3", "m4a", "opus", "wav", "flac", "original"]
CONTAINERS = ["mp4", "mkv", "webm"]

# Older saved settings and history used these single keys.
_LEGACY = {"best": "video:best:mp4", "1080p": "video:1080p:mp4", "720p": "video:720p:mp4",
           "480p": "video:480p:mp4", "mp3": "audio:mp3", "m4a": "audio:m4a"}

# Prefer the highest resolution, then the codec that plays natively in that container.
_SORT = {"mp4": "res,fps,vcodec:h264,acodec:aac", "webm": "res,fps,vcodec:vp9,acodec:opus"}
_MERGE = {"mp4": "mp4", "mkv": "mkv", "webm": "webm/mkv"}

_RETRY_ARGS = ["--retries", "10", "--fragment-retries", "10", "--extractor-retries", "3",
               "--concurrent-fragments", "4"]

# Errors that a browser-like TLS fingerprint often gets past.
_BLOCKED = re.compile(r"HTTP Error 403|cloudflare|impersonat|captcha|blocked|Got HTTP Error 429", re.I)
_SIDE_FILES = {".vtt", ".srt", ".ass", ".lrc", ".json", ".jpg", ".jpeg", ".png", ".webp"}
_ITEM = re.compile(r"Downloading item (\d+) of (\d+)")


def parse_format(format_str):
    """Return (kind, quality_or_audio, container). Unknown strings pass through as raw -f selectors."""
    value = _LEGACY.get(format_str, format_str or "video:best:mp4")
    parts = value.split(":")
    if parts[0] == "audio" and len(parts) >= 2 and parts[1] in AUDIO_FORMATS:
        return "audio", parts[1], None
    if parts[0] == "video" and len(parts) >= 2 and parts[1] in VIDEO_QUALITIES:
        container = parts[2] if len(parts) > 2 and parts[2] in CONTAINERS else "mp4"
        return "video", parts[1], container
    return "raw", value, None


def format_args(format_str):
    kind, value, container = parse_format(format_str)
    if kind == "audio":
        args = ["-f", "ba/b", "-x", "--audio-quality", "0"]
        if value != "original":
            args += ["--audio-format", value]
        return args
    if kind == "video":
        if value == "best":
            selector = "bv*+ba/b"
        else:
            h = value[:-1]
            # Final '/b' keeps sites without height info working.
            selector = f"bv*[height<={h}]+ba/b[height<={h}]/b"
        args = ["-f", selector]
        if container in _SORT:
            args += ["-S", _SORT[container]]
        return args + ["--merge-output-format", _MERGE[container]]
    return ["-f", value]


def format_label(format_str):
    kind, value, container = parse_format(format_str)
    if kind == "audio":
        return "Audio · " + ("original" if value == "original" else value.upper())
    if kind == "video":
        quality = {"best": "Best", "2160p": "4K"}.get(value, value)
        return f"{quality} · {container.upper()}"
    return value


def is_audio(format_str):
    return parse_format(format_str)[0] == "audio"


def parse_output_filepath(line):
    if "Destination:" in line:
        return line.split("Destination:", 1)[1].strip().strip('"').strip("'")
    if "Merging formats into" in line:
        part = line.split("Merging formats into", 1)[1].strip()
        return part.strip('"').strip("'")
    if " has already been downloaded" in line:
        part = line.split(" has already been downloaded", 1)[0]
        part = re.sub(r"^\[[^\]]+\]\s*", "", part).strip().strip('"').strip("'")
        return part or None
    if "Moving file" in line and " to " in line:
        part = line.split(" to ", 1)[1].strip().strip('"').strip("'")
        return part or None
    return None


def _cookie_args(cookies_from_browser, cookies_file=None):
    """Return yt-dlp cookie flags, or [] when disabled. A cookies.txt file wins over a browser."""
    if cookies_file:
        return ["--cookies", cookies_file]
    if cookies_from_browser and cookies_from_browser not in ("none", "off", ""):
        return ["--cookies-from-browser", cookies_from_browser]
    return []


def _filename_trim_length(output_dir):
    """Longest safe title length so the full output path stays within the
    Windows ~260-char limit. Clamped to a sensible [50, 200] range."""
    try:
        base = len(os.path.abspath(output_dir))
    except Exception:
        base = 40
    budget = 250 - base - 16
    return max(50, min(budget, 200))


def _engine_args(deno_path):
    args = ["--no-update", "--encoding", "utf-8"]
    if deno_path and os.path.isfile(deno_path):
        args += ["--js-runtimes", f"deno:{deno_path}"]
    return args


def build_metadata_command(ytdlp, url, cookies_from_browser=None, deno_path=None,
                           cookies_file=None, impersonate=False, playlist=False):
    cmd = [ytdlp, "--dump-single-json", "--no-warnings", "--flat-playlist"]
    cmd += ["--yes-playlist"] if playlist else ["--no-playlist"]
    cmd += _engine_args(deno_path)
    cmd += _cookie_args(cookies_from_browser, cookies_file)
    if impersonate:
        cmd += ["--impersonate", "chrome"]
    cmd += [url]
    return cmd


def parse_metadata_stdout(stdout):
    text = stdout.strip()
    if not text:
        raise ValueError("yt-dlp returned no metadata.")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                continue
    raise ValueError("yt-dlp returned invalid metadata.")


def max_height(info):
    heights = [f.get("height") for f in (info or {}).get("formats") or [] if f.get("height")]
    return max(heights) if heights else (info or {}).get("height")


def has_video(info):
    formats = (info or {}).get("formats") or []
    if not formats:
        return True  # Unknown: let the user choose.
    return any(f.get("vcodec") not in (None, "none") for f in formats)


def is_playlist(info):
    return (info or {}).get("_type") in ("playlist", "multi_video")


def playlist_count(info):
    info = info or {}
    return info.get("playlist_count") or len(info.get("entries") or [])


def needs_engine_update(text):
    low = (text or "").lower()
    return any(s in low for s in ("unable to extract", "please report this issue",
                                  "confirm you are on the latest version", "nsig extraction failed",
                                  "signature extraction failed"))


def summarize_ytdlp_error(text):
    raw = " ".join((text or "").split())
    low = raw.lower()
    if "private video" in low:
        return "Private video. Sign in or use cookies."
    if "not a bot" in low:
        return "YouTube needs sign-in/cookies for this video."
    if "sign in" in low or "login required" in low or "log in" in low or "cookies" in low and "--cookies" in low:
        return "This site needs you to be signed in. Turn on cookies in Settings."
    if "not available in your country" in low or "geo restrict" in low or "geo-restrict" in low:
        return "Not available in your region."
    if "drm" in low:
        return "This video is DRM-protected and can't be downloaded."
    if "unsupported url" in low:
        return "This site or link isn't supported."
    if "requested format is not available" in low:
        return "That quality isn't available. Try Best."
    if needs_engine_update(raw):
        return "The site changed. Update yt-dlp and try again."
    if "http error 403" in low:
        return "The site refused the download (403)."
    if "video unavailable" in low or "unavailable" in low:
        return "Video unavailable."
    if "playlist" in low and "no video" in low:
        return "Playlist URL needs a video URL."
    if not raw:
        return "yt-dlp failed."
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    error_lines = [line for line in lines if line.startswith("ERROR:")]
    msg = error_lines[-1] if error_lines else lines[-1]
    if msg.startswith("ERROR:"):
        msg = msg[6:].strip()
    return msg[:180] + ("..." if len(msg) > 180 else "")


class DownloadTask:
    def __init__(self, url, format_str, process=None, metadata=None):
        self.url = url
        self.format_str = format_str
        self.process = process
        self.cancelled = False
        self.metadata = metadata or {}
        self.done = threading.Event()
        self._stop_thread = None

    def cancel(self):
        self.cancelled = True
        if self.process and self.process.poll() is None:
            if self._stop_thread is None:
                self._stop_thread = threading.Thread(target=self._stop_process, daemon=True)
                self._stop_thread.start()

    def _stop_process(self):
        try:
            if os.name == "nt":
                # Stop only this download's tree, including a processing ffmpeg.
                subprocess.run(["taskkill", "/PID", str(self.process.pid), "/T", "/F"],
                               capture_output=True, timeout=10, creationflags=subprocess.CREATE_NO_WINDOW)
            if self.process.poll() is None:
                self.process.terminate()
        except (OSError, subprocess.TimeoutExpired):
            if self.process.poll() is None:
                self.process.terminate()


def _classify_url(url):
    """Return a short label for the URL source (for diagnostics, not UI)."""
    low = (url or "").lower()
    if "youtube.com" in low or "youtu.be" in low:
        return "youtube"
    if "tiktok.com" in low:
        return "tiktok"
    if "twitter.com" in low or "x.com" in low:
        return "twitter/x"
    return "other"


def _no_window():
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}


def _stem(path):
    """'clip.f137.mp4' and 'clip.mp4' are the same output; drop the format-id or temp suffix."""
    return re.sub(r"\.(?:f[\w.+~-]+|temp)$", "", os.path.splitext(path)[0])


class Downloader:
    def __init__(self, ytdlp_path=None, ffmpeg_path=None, deno_path=None):
        self.ytdlp = ytdlp_path or str(tool_path("yt-dlp.exe"))
        self.ffmpeg_dir = ffmpeg_path or str(tool_path("ffmpeg.exe").parent)
        self.deno = deno_path if deno_path is not None else str(tool_path("deno.exe"))
        self._diagnostics = deque(maxlen=20)

    def use_ytdlp(self, path):
        self.ytdlp = str(path)

    def _log_diagnostic(self, entry):
        """Append a timestamped diagnostic record (kept in memory only)."""
        entry["ts"] = datetime.now().isoformat(timespec="seconds")
        self._diagnostics.append(entry)

    @property
    def last_diagnostics(self):
        return list(self._diagnostics)

    def _version(self, exe, flag="--version"):
        try:
            r = subprocess.run([exe, flag], capture_output=True, text=True, timeout=10, **_no_window())
            lines = r.stdout.strip().splitlines()
            return lines[0] if lines else ""
        except Exception as e:
            return f"error: {e}"

    def diagnose_download_env(self):
        """Check yt-dlp, ffmpeg and Deno availability. Returns a dict with findings."""
        result = {"ytdlp_path": self.ytdlp, "ffmpeg_dir": self.ffmpeg_dir, "deno_path": self.deno}
        result["ytdlp_exists"] = os.path.isfile(self.ytdlp)
        ffmpeg_exe = os.path.join(self.ffmpeg_dir, "ffmpeg.exe")
        ffprobe_exe = os.path.join(self.ffmpeg_dir, "ffprobe.exe")
        result["ffmpeg_exists"] = os.path.isfile(ffmpeg_exe)
        result["ffprobe_exists"] = os.path.isfile(ffprobe_exe)
        result["deno_exists"] = bool(self.deno) and os.path.isfile(self.deno)
        result["ytdlp_version"] = self._version(self.ytdlp) if result["ytdlp_exists"] else "not found"
        result["ffmpeg_version"] = self._version(ffmpeg_exe, "-version") if result["ffmpeg_exists"] else "not found"
        result["deno_version"] = self._version(self.deno) if result["deno_exists"] else "not found"
        return result

    def get_metadata(self, url, callback=None, error_callback=None, cookies_from_browser=None,
                     cookies_file=None, playlist=False):
        def _run():
            diag = {"op": "fetch", "url_type": _classify_url(url), "playlist": playlist}
            try:
                if not os.path.isfile(self.ytdlp):
                    msg = f"yt-dlp executable was not found at {self.ytdlp}"
                    diag["error"] = msg
                    self._log_diagnostic(diag)
                    if error_callback:
                        error_callback(msg)
                    return
                r = None
                for impersonate in (False, True):
                    cmd = build_metadata_command(self.ytdlp, url, cookies_from_browser, self.deno,
                                                 cookies_file, impersonate, playlist)
                    try:
                        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120,
                                           encoding="utf-8", errors="replace", **_no_window())
                    except subprocess.TimeoutExpired:
                        diag["error"] = "metadata fetch timed out"
                        self._log_diagnostic(diag)
                        if error_callback:
                            error_callback("Fetching details took too long. Check the URL or your connection.")
                        return
                    if r.returncode == 0 or not _BLOCKED.search(r.stderr or ""):
                        break
                    diag["impersonate_retry"] = True
                diag["returncode"] = r.returncode
                if r.returncode != 0:
                    detail = r.stderr.strip() or r.stdout.strip()
                    err_summary = summarize_ytdlp_error(detail)
                    diag["error"] = err_summary
                    self._log_diagnostic(diag)
                    if error_callback:
                        error_callback(err_summary + "\n\n" + detail)
                    return
                info = parse_metadata_stdout(r.stdout)
                if diag.get("impersonate_retry"):
                    info["_getrip_impersonate"] = True
                diag["parse"] = "ok"
                diag["title"] = (info.get("title") or "")[:60]
                self._log_diagnostic(diag)
                if callback:
                    callback(info)
            except Exception as e:
                diag["error"] = str(e)[:200]
                self._log_diagnostic(diag)
                if error_callback:
                    error_callback(summarize_ytdlp_error(str(e)))

        t = threading.Thread(target=_run, daemon=True)
        t.start()
        return t

    def build_download_command(self, url, format_str, output_dir, filename_template,
                               cookies_from_browser=None, options=None):
        """Build the yt-dlp download command list (public for testing)."""
        options = options or {}
        cmd = [self.ytdlp]
        cmd += format_args(format_str)
        cmd += ["--newline", "--no-colors",
                "--progress-template", "download:download:%(progress)j",
                "--ffmpeg-location", self.ffmpeg_dir]
        cmd += _engine_args(self.deno)
        cmd += _RETRY_ARGS
        cmd += _cookie_args(cookies_from_browser, options.get("cookies_file"))
        if options.get("impersonate"):
            cmd += ["--impersonate", "chrome"]
        cmd += ["--trim-filenames", str(_filename_trim_length(output_dir)), "--windows-filenames"]
        audio = is_audio(format_str)
        if options.get("subs") and not audio:
            cmd += ["--sub-langs", "en.*,-live_chat", "--embed-subs"]
        if options.get("embed"):
            cmd += ["--embed-metadata"]
            if parse_format(format_str)[1] not in ("wav", "opus") and parse_format(format_str)[2] != "webm":
                cmd += ["--embed-thumbnail"]
        if options.get("chapters") and not audio:
            cmd += ["--embed-chapters"]
        template = filename_template
        if options.get("playlist"):
            cmd += ["--yes-playlist"]
            if options.get("playlist_items"):
                cmd += ["--playlist-items", options["playlist_items"]]
            template = "%(playlist_title,playlist_id|Playlist)s/%(playlist_index)03d - " + filename_template
        else:
            cmd += ["--no-playlist"]
        cmd += ["-o", template, "-P", output_dir, url]
        return cmd

    def _run_once(self, cmd, task, on_progress, on_item):
        if task.cancelled:
            return 0, "", [], None
        kwargs = {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE, "text": True, "bufsize": 1,
                  "encoding": "utf-8", "errors": "replace", **_no_window()}
        proc = subprocess.Popen(cmd, **kwargs)
        task.process = proc
        if task.cancelled:
            task.cancel()
        stderr_lines = []

        def _read_stderr():
            for err_line in proc.stderr:
                stderr_lines.append(err_line.rstrip())

        stderr_thread = threading.Thread(target=_read_stderr, daemon=True)
        stderr_thread.start()
        files, last_error = [], None
        for line in proc.stdout:
            if task.cancelled:
                break
            line = line.strip()
            if not line:
                continue
            payload = line[9:] if line.startswith("download:") else (line if line.startswith("{") else None)
            if payload is not None:
                try:
                    d = json.loads(payload)
                    if isinstance(d, dict) and (line.startswith("download:") or "downloaded_bytes" in d or "_percent_str" in d or "status" in d):
                        total = d.get("total_bytes") or d.get("total_bytes_estimate")
                        downloaded = d.get("downloaded_bytes")
                        if total and downloaded is not None:
                            pct = max(0.0, min(100.0, downloaded / total * 100))
                        else:
                            pct_raw = str(d.get("_percent_str", "0%")).strip().rstrip("%")
                            try:
                                pct = max(0.0, min(100.0, float(pct_raw)))
                            except ValueError:
                                pct = 0.0
                        if on_progress:
                            on_progress(pct, d.get("_speed_str", ""), d.get("_eta_str", ""), d.get("status", "downloading"))
                        continue
                except (json.JSONDecodeError, ValueError, TypeError):
                    if line.startswith("download:"):
                        continue
            if line.startswith("ERROR:"):
                last_error = summarize_ytdlp_error(line)
            elif "[Merger]" in line or "[ExtractAudio]" in line:
                if on_progress:
                    on_progress(100, "", "", "processing")
            item = _ITEM.search(line)
            if item and on_item:
                on_item(int(item.group(1)), int(item.group(2)))
            path = parse_output_filepath(line)
            if path and os.path.splitext(path)[1].lower() not in _SIDE_FILES:
                if files and _stem(files[-1]) == _stem(path):
                    files[-1] = path  # merged/converted output replaces its parts
                else:
                    files.append(path)
        proc.wait()
        stderr_thread.join(timeout=5)
        return proc.returncode, "\n".join(stderr_lines), files, last_error

    def download(self, url, format_str, output_dir, filename_template,
                 on_progress=None, on_complete=None, on_error=None,
                 cookies_from_browser=None, on_cancelled=None, options=None, on_item=None):
        task = DownloadTask(url, format_str)
        options = dict(options or {})

        def _run():
            diag = {"op": "download", "url_type": _classify_url(url), "format": format_str,
                    "ffmpeg_dir": self.ffmpeg_dir}
            try:
                if not os.path.isfile(self.ytdlp):
                    msg = f"yt-dlp executable was not found at {self.ytdlp}"
                    diag["error"] = msg
                    self._log_diagnostic(diag)
                    if on_error and not task.cancelled:
                        on_error(msg)
                    return
                if output_dir:
                    os.makedirs(output_dir, exist_ok=True)
                while True:
                    cmd = self.build_download_command(url, format_str, output_dir, filename_template,
                                                      cookies_from_browser, options)
                    rc, stderr_text, files, last_error = self._run_once(cmd, task, on_progress, on_item)
                    if task.cancelled:
                        return
                    if rc != 0 and not options.get("impersonate") and _BLOCKED.search(stderr_text):
                        options["impersonate"] = True
                        diag["impersonate_retry"] = True
                        continue
                    break
                if rc != 0:
                    real_error = summarize_ytdlp_error(stderr_text) if stderr_text.strip() else last_error
                    error_msg = real_error or last_error or f"yt-dlp exited with code {rc}"
                    diag["error"] = error_msg
                    self._log_diagnostic(diag)
                    if on_error:
                        on_error(error_msg + ("\n\n" + stderr_text if stderr_text else ""))
                else:
                    filepath = os.path.dirname(files[-1]) if (options.get("playlist") and len(files) > 1) else (files[-1] if files else None)
                    diag["result"] = "ok"
                    diag["files"] = len(files)
                    self._log_diagnostic(diag)
                    if on_complete:
                        on_complete(filepath)
            except Exception as e:
                diag["error"] = str(e)[:200]
                self._log_diagnostic(diag)
                if on_error and not task.cancelled:
                    on_error(str(e))
            finally:
                if task._stop_thread:
                    task._stop_thread.join(timeout=12)
                task.done.set()
                if task.cancelled and on_cancelled:
                    on_cancelled()

        threading.Thread(target=_run, daemon=True).start()
        return task

    @staticmethod
    def download_thumbnail(thumb_url, callback=None):
        """Download a thumbnail image URL. Calls callback(PIL.Image) or callback(None)."""
        def _run():
            try:
                from PIL import Image
                from io import BytesIO
                req = urllib.request.Request(thumb_url, headers={"User-Agent": "Mozilla/5.0"})
                data = urllib.request.urlopen(req, timeout=10).read()
                img = Image.open(BytesIO(data))
                img.load()
                if callback:
                    callback(img)
            except Exception:
                if callback:
                    callback(None)

        threading.Thread(target=_run, daemon=True).start()
