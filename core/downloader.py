import json, os, subprocess, threading, urllib.request
from collections import deque
from datetime import datetime

from core.paths import bundled_root

_ROOT = bundled_root()

_FORMAT_MAP = {
    "best": ["-f", "bv*+ba/b"],
    "1080p": ["-f", "bv*[height<=1080]+ba/b[height<=1080]"],
    "720p": ["-f", "bv*[height<=720]+ba/b[height<=720]"],
    "480p": ["-f", "bv*[height<=480]+ba/b[height<=480]"],
    "mp3": ["-f", "ba/b", "-x", "--audio-format", "mp3", "--audio-quality", "0"],
    "m4a": ["-f", "ba/b", "-x", "--audio-format", "m4a", "--audio-quality", "0"],
}

_AUDIO_FORMATS = {"mp3", "m4a"}


def parse_output_filepath(line):
    if "Destination:" in line:
        return line.split("Destination:", 1)[1].strip().strip('"').strip("'")
    if "Merging formats into" in line:
        part = line.split("Merging formats into", 1)[1].strip()
        return part.strip('"').strip("'")
    return None


def _cookie_args(cookies_from_browser):
    """Return yt-dlp cookie flags for a browser name, or [] when disabled."""
    if cookies_from_browser and cookies_from_browser not in ("none", "off", ""):
        return ["--cookies-from-browser", cookies_from_browser]
    return []


def _filename_trim_length(output_dir):
    """Longest safe title length so the full output path stays within the
    Windows ~260-char limit. Long titles get shortened; normal ones are
    untouched. Clamped to a sensible [50, 200] range."""
    try:
        base = len(os.path.abspath(output_dir))
    except Exception:
        base = 40
    # Reserve room for a path separator, the extension, and a small margin.
    budget = 250 - base - 16
    return max(50, min(budget, 200))


def build_metadata_command(ytdlp, url, cookies_from_browser=None):
    cmd = [ytdlp, "--dump-single-json", "--no-warnings", "--no-playlist"]
    cmd += _cookie_args(cookies_from_browser)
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


def summarize_ytdlp_error(text):
    raw = " ".join((text or "").split())
    low = raw.lower()
    if "private video" in low:
        return "Private video. Sign in or use cookies."
    if "sign in" in low or "cookies" in low or "not a bot" in low:
        return "YouTube needs sign-in/cookies for this video."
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


class Downloader:
    def __init__(self, ytdlp_path=None, ffmpeg_path=None):
        self.ytdlp = ytdlp_path or str(_ROOT / "yt-dlp.exe")
        self.ffmpeg_dir = ffmpeg_path or str(_ROOT)
        self._diagnostics = deque(maxlen=20)

    def _log_diagnostic(self, entry):
        """Append a timestamped diagnostic record (kept in memory only)."""
        entry["ts"] = datetime.now().isoformat(timespec="seconds")
        self._diagnostics.append(entry)

    @property
    def last_diagnostics(self):
        """Return recent diagnostic entries as a list (newest last)."""
        return list(self._diagnostics)

    def diagnose_download_env(self):
        """Check yt-dlp and ffmpeg availability. Returns a dict with findings."""
        result = {"ytdlp_path": self.ytdlp, "ffmpeg_dir": self.ffmpeg_dir}
        result["ytdlp_exists"] = os.path.isfile(self.ytdlp)
        ffmpeg_exe = os.path.join(self.ffmpeg_dir, "ffmpeg.exe")
        result["ffmpeg_exists"] = os.path.isfile(ffmpeg_exe)
        # Try getting yt-dlp version
        if result["ytdlp_exists"]:
            try:
                kwargs = {}
                if os.name == "nt":
                    kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
                r = subprocess.run(
                    [self.ytdlp, "--version"],
                    capture_output=True, text=True, timeout=10, **kwargs,
                )
                result["ytdlp_version"] = r.stdout.strip()
            except Exception as e:
                result["ytdlp_version"] = f"error: {e}"
        else:
            result["ytdlp_version"] = "not found"
        # Try getting ffmpeg version
        if result["ffmpeg_exists"]:
            try:
                kwargs = {}
                if os.name == "nt":
                    kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
                r = subprocess.run(
                    [ffmpeg_exe, "-version"],
                    capture_output=True, text=True, timeout=10, **kwargs,
                )
                first_line = r.stdout.strip().splitlines()[0] if r.stdout.strip() else ""
                result["ffmpeg_version"] = first_line
            except Exception as e:
                result["ffmpeg_version"] = f"error: {e}"
        else:
            result["ffmpeg_version"] = "not found"
        return result

    def get_metadata(self, url, callback=None, error_callback=None, cookies_from_browser=None):
        def _run():
            diag = {
                "op": "fetch",
                "url_type": _classify_url(url),
                "command_mode": "--dump-single-json --no-playlist",
            }
            try:
                kwargs = {}
                if os.name == "nt":
                    kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
                cmd = build_metadata_command(self.ytdlp, url, cookies_from_browser)
                try:
                    r = subprocess.run(
                        cmd, capture_output=True, text=True, timeout=90, **kwargs,
                    )
                except subprocess.TimeoutExpired:
                    diag["error"] = "metadata fetch timed out"
                    self._log_diagnostic(diag)
                    if error_callback:
                        error_callback("Fetching details took too long. Check the URL or your connection.")
                    return
                diag["returncode"] = r.returncode
                diag["stdout_len"] = len(r.stdout)
                diag["stderr_len"] = len(r.stderr)
                if r.returncode != 0:
                    err_summary = summarize_ytdlp_error(r.stderr.strip() or r.stdout.strip())
                    diag["error"] = err_summary
                    self._log_diagnostic(diag)
                    if error_callback:
                        error_callback(err_summary + "\n\n" + (r.stderr.strip() or r.stdout.strip()))
                    return
                info = parse_metadata_stdout(r.stdout)
                diag["parse"] = "ok"
                diag["title"] = info.get("title", "")[:60]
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
                               cookies_from_browser=None):
        """Build the yt-dlp download command list (public for testing)."""
        cmd = [self.ytdlp]
        cmd += _FORMAT_MAP.get(format_str, ["-f", format_str])
        cmd += [
            "--newline", "--no-colors",
            '--progress-template', 'download:%(progress)j',
            "--ffmpeg-location", self.ffmpeg_dir,
        ]
        cmd += _cookie_args(cookies_from_browser)
        # Keep long titles from overflowing the Windows path limit.
        cmd += ["--trim-filenames", str(_filename_trim_length(output_dir)),
                "--windows-filenames"]
        if format_str not in _AUDIO_FORMATS:
            cmd += ["--merge-output-format", "mp4"]
        cmd += ["--no-playlist", "-o", filename_template, "-P", output_dir, url]
        return cmd

    def download(self, url, format_str, output_dir, filename_template,
                 on_progress=None, on_complete=None, on_error=None,
                 cookies_from_browser=None, on_cancelled=None):
        task = DownloadTask(url, format_str)

        def _run():
            diag = {
                "op": "download",
                "url_type": _classify_url(url),
                "format": format_str,
                "ffmpeg_dir": self.ffmpeg_dir,
            }
            try:
                cmd = self.build_download_command(
                    url, format_str, output_dir, filename_template,
                    cookies_from_browser)

                kwargs = {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE,
                          "text": True, "bufsize": 1}
                if os.name == "nt":
                    kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW

                proc = subprocess.Popen(cmd, **kwargs)
                task.process = proc
                if task.cancelled:
                    task.cancel()

                # Read stderr in a background thread so it doesn't block.
                stderr_lines = []

                def _read_stderr():
                    for err_line in proc.stderr:
                        stderr_lines.append(err_line.rstrip())

                stderr_thread = threading.Thread(target=_read_stderr, daemon=True)
                stderr_thread.start()

                filepath = None
                last_error = None
                for line in proc.stdout:
                    if task.cancelled:
                        break
                    line = line.strip()
                    if not line:
                        continue

                    if line.startswith("download:"):
                        try:
                            d = json.loads(line[9:])
                            total = d.get("total_bytes") or d.get("total_bytes_estimate")
                            downloaded = d.get("downloaded_bytes")
                            if total and downloaded:
                                pct = downloaded / total * 100
                            else:
                                raw = d.get("_percent_str", "0%").strip().rstrip("%")
                                pct = float(raw)
                            speed = d.get("_speed_str", "")
                            eta = d.get("_eta_str", "")
                            status = d.get("status", "downloading")
                            if on_progress:
                                on_progress(pct, speed, eta, status)
                        except (json.JSONDecodeError, ValueError):
                            pass
                    elif line.startswith("ERROR:"):
                        last_error = summarize_ytdlp_error(line)
                    elif "[Merger]" in line or "[ExtractAudio]" in line:
                        if on_progress:
                            on_progress(100, "", "", "processing")
                    parsed_filepath = parse_output_filepath(line)
                    if parsed_filepath:
                        filepath = parsed_filepath

                proc.wait()
                stderr_thread.join(timeout=5)

                if task.cancelled:
                    return

                # Build the best error message from stderr if available.
                if proc.returncode != 0:
                    stderr_text = "\n".join(stderr_lines)
                    real_error = summarize_ytdlp_error(stderr_text) if stderr_text.strip() else last_error
                    error_msg = real_error or last_error or f"yt-dlp exited with code {proc.returncode}"
                    diag["error"] = error_msg
                    diag["stderr_len"] = len(stderr_text)
                    self._log_diagnostic(diag)
                    if on_error:
                        on_error(error_msg + ("\n\n" + stderr_text if stderr_text else ""))
                else:
                    diag["result"] = "ok"
                    diag["filepath"] = (filepath or "")[:120]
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
                data = urllib.request.urlopen(thumb_url, timeout=10).read()
                img = Image.open(BytesIO(data))
                if callback:
                    callback(img)
            except Exception:
                if callback:
                    callback(None)

        threading.Thread(target=_run, daemon=True).start()
