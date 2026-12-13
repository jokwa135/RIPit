from pathlib import Path
from tkinter import filedialog
import re
import threading
import customtkinter as ctk
from core.paths import bin_dir
from core.updater import APP_VERSION, update_ytdlp
from ui.theme import COLORS, ACCENT_NAMES, BACKDROP_NAMES
from ui.controls import Button, Dropdown, ScrollFrame, entry, label
from ui.download_view import FORMAT_MAP, FORMAT_OPTIONS

COOKIE_MAP = {"None": "none", "Firefox": "firefox", "Chrome": "chrome", "Edge": "edge", "Brave": "brave", "Opera": "opera", "Vivaldi": "vivaldi"}


def valid_template(value):
    if not value.strip() or any(ord(c) < 32 for c in value):
        return False
    # Accept yt-dlp's field expressions and conversion types, not just title.
    remaining = re.sub(r"%%|%\([^)]+\)[#0 +\-]*\d*(?:\.\d+)?[a-zA-Z]", "", value)
    return "%" not in remaining


class SettingsView(ctk.CTkFrame):
    def __init__(self, master, config, downloader=None, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self._config = config
        self._downloader = downloader
        self._engine_loaded = False
        self._updating_ytdlp = False
        label(self, "Settings", 24, True).pack(fill="x", padx=24, pady=(18, 0))
        self.status = label(self, "Changes save automatically. Existing jobs keep their settings.", 12, secondary=True)
        self.status.pack(fill="x", padx=24, pady=(0, 12))
        self.scroll = ScrollFrame(self, fg_color="transparent", corner_radius=0)
        self.scroll.pack(fill="both", expand=True, padx=20, pady=(0, 16))
        downloads = self._section("Downloads")
        label(downloads, "Download folder", 14, True).pack(fill="x")
        row = ctk.CTkFrame(downloads, fg_color="transparent")
        row.pack(fill="x", pady=(4, 12))
        self._dir_entry = entry(row)
        self._dir_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self._dir_entry.bind("<FocusOut>", lambda e: self._save_dir(), add="+")
        self._dir_entry.bind("<Return>", lambda e: self._save_dir())
        Button(row, "Browse", width=84, command=self._browse_dir).pack(side="right")
        self._format_menu = self._choice(downloads, "Default format", FORMAT_OPTIONS, self._format)
        label(downloads, "Filename template", 14, True).pack(fill="x", pady=(8, 4))
        self._tpl_entry = entry(downloads)
        self._tpl_entry.pack(fill="x")
        self._tpl_entry.bind("<FocusOut>", lambda e: self._save_template(), add="+")
        self._tpl_entry.bind("<Return>", lambda e: self._save_template())
        self._help(downloads, "Variables: %(title)s, %(uploader)s, %(ext)s, %(id)s, %(upload_date)s")
        appearance = self._section("Appearance")
        self._mode_menu = self._choice(appearance, "Mode", ["Dark", "Light"], lambda value: self.winfo_toplevel().set_mode(value.lower()))
        self._accent_menu = self._choice(appearance, "Accent", list(ACCENT_NAMES.values()), self._accent)
        self._backdrop_menu = self._choice(appearance, "Backdrop", list(BACKDROP_NAMES.values()), self._backdrop)
        self._help(appearance, "Graphite + Electric Cyan is the reference look. Your saved palette is always retained. Motion is reduced throughout the interface.")
        privacy = self._section("Privacy")
        self._cookie_menu = self._choice(privacy, "Browser cookies (optional)", list(COOKIE_MAP), self._cookies)
        self._help(privacy, "Off by default. Selecting a browser lets yt-dlp use its login cookies for your explicit previews and downloads. Nothing is read when you open Settings. Close the browser first if its cookie store is locked.")
        engine = self._section("Engine")
        engine_row = ctk.CTkFrame(engine, fg_color="transparent")
        engine_row.pack(fill="x", pady=4)
        self._engine_label = label(engine_row, "Checking tools…", 12, secondary=True, wraplength=340, justify="left")
        self._engine_label.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self._update_ytdlp_btn = Button(engine_row, "Update yt-dlp", width=132, command=self._update_ytdlp)
        self._update_ytdlp_btn.pack(side="right")
        about = self._section("About")
        label(about, f"GetRip v{APP_VERSION} · by J.S.", bold=True).pack(fill="x")
        label(about, "Powered by yt-dlp and ffmpeg.", secondary=True).pack(fill="x")
        self.refresh_values()

    def _section(self, title):
        card = ctk.CTkFrame(self.scroll, fg_color=COLORS["surface"], border_color=COLORS["border"], border_width=1, corner_radius=10)
        card.pack(fill="x", pady=(0, 12))
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=16)
        label(inner, title, 16, True).pack(fill="x", pady=(0, 12))
        return inner

    def _choice(self, parent, title, values, command):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=4)
        label(row, title).pack(side="left")
        menu = Dropdown(row, values, command=command, width=220)
        menu.pack(side="right")
        return menu

    def _help(self, parent, text):
        help_label = label(parent, text, 12, secondary=True, wraplength=450, justify="left")
        help_label.pack(fill="x", pady=(8, 0))
        parent.bind("<Configure>", lambda e: help_label.configure(wraplength=max(200, int(e.width / self._get_widget_scaling()))), add="+")

    def refresh_values(self):
        for field, key in ((self._dir_entry, "output_dir"), (self._tpl_entry, "filename_template")):
            field.delete(0, "end")
            field.insert(0, self._config.get(key, ""))
        self._mode_menu.set(self._config.get("theme", "dark").title())
        self._accent_menu.set(ACCENT_NAMES.get(self._config.get("accent"), "Electric Cyan"))
        self._backdrop_menu.set(BACKDROP_NAMES.get(self._config.get("backdrop"), "Graphite"))
        self._format_menu.set(next((k for k, v in FORMAT_MAP.items() if v == self._config.get("default_format")), "Best Quality"))
        self._cookie_menu.set(next((k for k, v in COOKIE_MAP.items() if v == self._config.get("cookies_browser")), "None"))
        if not self._engine_loaded and not self._updating_ytdlp:
            self._load_engine_info()

    def _load_engine_info(self):
        if not self._downloader or not hasattr(self._downloader, "diagnose_download_env"):
            self._engine_loaded = True
            self._engine_label.configure(text="Engine status unavailable in test mode")
            self._update_ytdlp_btn.configure(state="disabled")
            return
        self._engine_loaded = True

        def _worker():
            env = self._downloader.diagnose_download_env()
            yt_ver = env.get("ytdlp_version", "not found")
            deno_ver = (env.get("deno_version", "not found") or "not found").splitlines()[0]
            if deno_ver.startswith("deno "):
                deno_ver = deno_ver.split(" ", 2)[1]
            ff_ver = env.get("ffmpeg_version", "not found")
            if ff_ver.startswith("ffmpeg version "):
                ff_ver = ff_ver[len("ffmpeg version "):].split(" ", 1)[0].split("-", 1)[0]
            summary = f"yt-dlp {yt_ver} · Deno {deno_ver} · FFmpeg {ff_ver}"
            try:
                self.after(0, lambda: self._set_engine_summary(summary))
            except RuntimeError:
                pass

        threading.Thread(target=_worker, daemon=True).start()

    def _set_engine_summary(self, summary):
        if self.winfo_exists():
            self._engine_label.configure(text=summary)

    def _update_ytdlp(self):
        if self._updating_ytdlp or not self._downloader or not hasattr(self._downloader, "diagnose_download_env"):
            return
        self._updating_ytdlp = True
        self._update_ytdlp_btn.configure(text="Updating…", state="disabled")
        self._feedback("Updating yt-dlp…")

        def _done(ok, result):
            try:
                self.after(0, lambda: self._on_ytdlp_updated(ok, result))
            except RuntimeError:
                pass

        update_ytdlp(self._downloader.ytdlp, _done)

    def _on_ytdlp_updated(self, ok, result):
        if not self.winfo_exists():
            return
        self._updating_ytdlp = False
        self._update_ytdlp_btn.configure(text="Update yt-dlp", state="normal")
        if ok:
            self._downloader.use_ytdlp(bin_dir() / "yt-dlp.exe")
            self._engine_loaded = False
            self._load_engine_info()
            self._feedback(f"yt-dlp updated to {result}.")
        else:
            self._feedback(result, error=True)

    def _feedback(self, text, error=False):
        self.status.configure(text=text, text_color=COLORS["error" if error else "text_secondary"], wraplength=540)

    def _browse_dir(self):
        path = filedialog.askdirectory(parent=self, initialdir=self._config.get("output_dir"))
        if path:
            self._dir_entry.delete(0, "end")
            self._dir_entry.insert(0, path)
            self._save_dir()

    def _save_dir(self):
        path = self._dir_entry.get().strip()
        if path == self._config.get("output_dir"):
            return
        if not path:
            self._feedback("Choose a download folder. The previous folder is unchanged.", True)
            return
        try:
            Path(path).mkdir(parents=True, exist_ok=True)
        except (OSError, ValueError):
            self._feedback("That folder cannot be used. The previous folder is unchanged.", True)
            return
        self._config.set("output_dir", path)
        self._feedback("Download folder saved.")

    def _save_template(self):
        value = self._tpl_entry.get().strip()
        if value == self._config.get("filename_template"):
            return
        if not valid_template(value):
            self._feedback("Invalid filename template. The previous template is unchanged.", True)
            return
        self._config.set("filename_template", value)
        self._feedback("Filename template saved.")

    def _format(self, choice):
        self._config.set("default_format", FORMAT_MAP[choice])
        view = self.winfo_toplevel()._views["downloads"]
        view._format_menu.set(choice)
        view._batch_format_menu.set(choice)
        self._feedback("Default format saved.")

    def _accent(self, choice):
        self.winfo_toplevel().reapply_theme(accent=next(k for k, v in ACCENT_NAMES.items() if v == choice))
        self._feedback("Accent saved.")

    def _backdrop(self, choice):
        self.winfo_toplevel().reapply_theme(backdrop=next(k for k, v in BACKDROP_NAMES.items() if v == choice))
        self._feedback("Backdrop saved.")

    def _cookies(self, choice):
        self._config.set("cookies_browser", COOKIE_MAP[choice])
        self._feedback("Cookies off." if choice == "None" else f"{choice} cookies enabled for future previews and downloads.")