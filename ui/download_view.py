import os
from collections import deque
from datetime import datetime
from urllib.parse import urlsplit
from tkinter import filedialog
import customtkinter as ctk
from PIL import ImageOps
from ui.theme import COLORS, FONT_FAMILY
from ui.controls import Button, Dropdown, ScrollFrame, entry, label, show_details, redact_diagnostics

FORMAT_MAP = {"Best Quality": "best", "1080p": "1080p", "720p": "720p", "480p": "480p", "Audio MP3": "mp3", "Audio M4A": "m4a"}
FORMAT_OPTIONS = list(FORMAT_MAP)
TERMINAL = {"complete", "failed", "cancelled"}


def valid_url(value):
    try:
        parsed = urlsplit(value)
        return parsed.scheme in ("http", "https") and bool(parsed.hostname) and not any(c.isspace() for c in value)
    except ValueError:
        return False


def parse_batch(raw):
    urls, invalid = [], []
    for number, line in enumerate(raw.splitlines(), 1):
        value = line.strip()
        if value:
            if valid_url(value):
                urls.append(value)
            else:
                invalid.append(number)
    return urls, invalid


def _format_duration(seconds):
    if not seconds:
        return "Duration unavailable"
    minutes, seconds = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes}:{seconds:02d}"


class DownloadItem(ctk.CTkFrame):
    def __init__(self, master, job, on_cancel, on_remove):
        super().__init__(master, fg_color=COLORS["surface"], border_color=COLORS["border"], border_width=1, corner_radius=10)
        self.job, self.task, self.status = job, None, "queued"
        self.slot_held, self.error = False, ""
        self.grid_columnconfigure(0, weight=1)
        self.title_label = label(self, job["title"], bold=True, wraplength=360, justify="left")
        self.title_label.grid(row=0, column=0, sticky="ew", padx=16, pady=(10, 0))
        self.action = Button(self, "Cancel", width=84, command=lambda: on_cancel(self))
        self.action.grid(row=0, column=1, rowspan=2, padx=(8, 12), pady=8)
        self.status_label = label(self, "Queued", 12, secondary=True, wraplength=360, justify="left")
        self.status_label.grid(row=1, column=0, sticky="ew", padx=16)
        self.progress = ctk.CTkProgressBar(self, height=6, fg_color=COLORS["border"], progress_color=COLORS["accent"])
        self.progress.grid(row=2, column=0, columnspan=2, sticky="ew", padx=16, pady=(6, 10))
        self.progress.set(0)
        self.details = Button(self, "Details", width=84, command=self.show_details)
        self.remove = on_remove
        self.bind("<Configure>", self._resize, add="+")

    def _resize(self, event):
        width = max(160, int(event.width / self._get_widget_scaling()) - 140)
        self.title_label.configure(wraplength=width)
        self.status_label.configure(wraplength=width)

    def set_state(self, state, text=None):
        self.status = state
        role = "success" if state == "complete" else "error" if state == "failed" else "text_secondary"
        self.status_label.configure(text=text or state.title(), text_color=COLORS[role])
        self.progress.configure(progress_color=COLORS[role if state in TERMINAL else "accent"])
        if state == "complete":
            self.progress.set(1)
        if state in TERMINAL:
            self.action.configure(text="Remove", state="normal", command=lambda: self.remove(self))
        elif state == "cancelling":
            self.action.configure(text="Stopping", state="disabled")
        if state == "failed":
            self.details.grid(row=3, column=0, sticky="w", padx=16, pady=(0, 10))

    def show_details(self):
        show_details(self, "Download details", self.error or self.job["title"])


class DownloadView(ctk.CTkFrame):
    _BATCH_MAX = 3

    def __init__(self, master, downloader, config, history, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self._downloader, self._config, self._history = downloader, config, history
        self._metadata, self._preview_url = None, None
        self._fetching, self._request_id = False, 0
        self._items, self._batch_pending = [], deque()
        self._batch_active, self._batch_open, self._closing = 0, False, False
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(5, weight=1)
        heading = ctk.CTkFrame(self, fg_color="transparent")
        heading.grid(row=0, column=0, sticky="ew", padx=24, pady=(18, 8))
        label(heading, "Downloads", 24, True).pack(anchor="w")
        label(heading, "Add a link, choose a format, save locally.", secondary=True).pack(anchor="w")
        tabs = ctk.CTkFrame(self, fg_color="transparent")
        tabs.grid(row=1, column=0, sticky="ew", padx=24, pady=(0, 8))
        self.single_btn = Button(tabs, "Single link", command=lambda: self.set_mode(False))
        self.single_btn.pack(side="left", padx=(0, 8))
        self.batch_btn = Button(tabs, "Batch", command=lambda: self.set_mode(True))
        self.batch_btn.pack(side="left")
        self.composer = ScrollFrame(self, height=210, fg_color=COLORS["surface"], corner_radius=10)
        # CTkScrollableFrame.configure(height=...) only resizes its canvas.
        # Disable the outer frame's propagation so content cannot reclaim space
        # reserved for the queue at the supported minimum window size.
        self.composer._parent_frame.grid_propagate(False)
        self.composer.grid(row=2, column=0, sticky="ew", padx=24)
        self.composer.grid_columnconfigure(0, weight=1)
        self.single = ctk.CTkFrame(self.composer, fg_color="transparent")
        self.single.grid_columnconfigure(0, weight=1)
        label(self.single, "Media URL", 12, True).grid(row=0, column=0, sticky="w")
        self._url_entry = entry(self.single, placeholder_text="https://…")
        self._url_entry.grid(row=1, column=0, sticky="ew", padx=(0, 8))
        self._url_entry.bind("<Return>", lambda e: self._fetch_metadata())
        self._url_entry.bind("<KeyRelease>", self._url_changed, add="+")
        Button(self.single, "Paste", width=72, command=self._paste_url).grid(row=1, column=1, padx=(0, 8))
        self._fetch_btn = Button(self.single, "Preview", primary=True, command=self._fetch_metadata)
        self._fetch_btn.grid(row=1, column=2)
        self.preview = ctk.CTkFrame(self.single, fg_color="transparent")
        self.preview.grid_columnconfigure(1, weight=1)
        self._media_thumb = label(self.preview, "Preview", secondary=True, width=120, height=72)
        self._media_thumb.grid(row=0, column=0, rowspan=2, padx=(0, 12), sticky="n")
        self._media_title = label(self.preview, "", 16, True, wraplength=320, justify="left")
        self._media_title.grid(row=0, column=1, sticky="ew")
        self._media_meta = label(self.preview, "", 12, secondary=True, wraplength=320, justify="left")
        self._media_meta.grid(row=1, column=1, sticky="ew")
        self.preview.bind("<Configure>", lambda e: self._media_title.configure(wraplength=max(160, int(e.width / self._get_widget_scaling()) - 145)))
        actions = ctk.CTkFrame(self.single, fg_color="transparent")
        actions.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(12, 0))
        label(actions, "Format", 12).pack(side="left", padx=(0, 8))
        self._format_menu = Dropdown(actions, FORMAT_OPTIONS)
        self._format_menu.set(self._default_format())
        self._format_menu.pack(side="left")
        self._dl_btn = Button(actions, "Download", primary=True, command=self._start_download, state="disabled")
        self._dl_btn.pack(side="right")
        self.batch = ctk.CTkFrame(self.composer, fg_color="transparent")
        label(self.batch, "One URL per line · Up to 3 batch downloads at once", 12, secondary=True).pack(anchor="w")
        self._batch_text = ctk.CTkTextbox(self.batch, height=80, wrap="word", font=(FONT_FAMILY, 14),
                                         fg_color=COLORS["input_bg"], text_color=COLORS["text"], border_width=2, border_color=COLORS["border"])
        self._batch_text.pack(fill="x", pady=8)
        self._batch_text.bind("<KeyRelease>", lambda e: self._batch_feedback())
        self._batch_text.bind("<Tab>", lambda e: self._tab_from_batch(False))
        self._batch_text.bind("<Shift-Tab>", lambda e: self._tab_from_batch(True))
        self._batch_text.bind("<FocusIn>", lambda e: self._batch_text.configure(border_color=COLORS["focus"]))
        self._batch_text.bind("<FocusOut>", lambda e: self._batch_text.configure(border_color=COLORS["border"]))
        self.batch_count = label(self.batch, "0 links", 12, secondary=True)
        self.batch_count.pack(anchor="w")
        row = ctk.CTkFrame(self.batch, fg_color="transparent")
        row.pack(fill="x", pady=(4, 0))
        self._batch_format_menu = Dropdown(row, FORMAT_OPTIONS)
        self._batch_format_menu.set(self._default_format())
        self._batch_format_menu.pack(side="left")
        self._download_all_btn = Button(row, "Add to queue", primary=True, command=self._download_all)
        self._download_all_btn.pack(side="right")
        self.error_row = ctk.CTkFrame(self.composer, fg_color="transparent")
        self.error_row.grid_columnconfigure(0, weight=1)
        self._error_label = label(self.error_row, "", 12, wraplength=350, justify="left")
        self._error_label.grid(row=0, column=0, sticky="ew")
        Button(self.error_row, "Details", width=84, command=lambda: show_details(self, "Preview details", self._error)).grid(row=0, column=1, padx=8)
        destination = ctk.CTkFrame(self, fg_color="transparent")
        destination.grid(row=3, column=0, sticky="ew", padx=24, pady=8)
        destination.grid_columnconfigure(1, weight=1)
        label(destination, "Save to", 12, True).grid(row=0, column=0, padx=(0, 8))
        self._destination = entry(destination)
        self._destination.grid(row=0, column=1, sticky="ew")
        Button(destination, "Change", width=76, command=self._change_destination).grid(row=0, column=2, padx=8)
        Button(destination, "Open", width=64, command=self._open_destination).grid(row=0, column=3)
        queue_header = ctk.CTkFrame(self, fg_color="transparent")
        queue_header.grid(row=4, column=0, sticky="ew", padx=24, pady=(0, 8))
        self.queue_label = label(queue_header, "Queue · 0 active · 0 waiting", 16, True)
        self.queue_label.pack(side="left")
        Button(queue_header, "Clear completed", width=132, command=self._clear_completed).pack(side="right")
        self._queue_frame = ScrollFrame(self, height=80, fg_color="transparent", corner_radius=0)
        self._queue_frame.grid(row=5, column=0, sticky="nsew", padx=20, pady=(0, 16))
        self._empty_queue = label(self._queue_frame, "Ready when you are\nPreview a link, or add several in Batch.", 16, secondary=True, justify="left")
        self._empty_queue.pack(fill="x", padx=12, pady=24)
        self.bind("<Configure>", self._resize, add="+")
        self.set_mode(False)
        self.refresh_destination()

    def _resize(self, event):
        height = min(240, max(100, int(event.height / self._get_widget_scaling()) - 400))
        self.composer.configure(height=height)
        self.composer._parent_frame.configure(height=height + 20)

    def _tab_from_batch(self, backwards):
        widget = self._batch_text._textbox
        (widget.tk_focusPrev() if backwards else widget.tk_focusNext()).focus_set()
        return "break"

    def _default_format(self):
        return next((name for name, value in FORMAT_MAP.items() if value == self._config.get("default_format")), "Best Quality")

    def set_mode(self, batch):
        self._batch_open = batch
        self.single.grid_remove()
        self.batch.grid_remove()
        (self.batch if batch else self.single).grid(row=0, column=0, sticky="ew", padx=10, pady=8)
        self.single_btn.selected, self.batch_btn.selected = not batch, batch
        self.single_btn.refresh_theme()
        self.batch_btn.refresh_theme()
        self.error_row.grid_remove()
        self.composer._parent_canvas.yview_moveto(0)

    def refresh_destination(self):
        self._destination.configure(state="normal")
        self._destination.delete(0, "end")
        self._destination.insert(0, self._config.get("output_dir", "."))
        self._destination.configure(state="readonly")

    def _change_destination(self):
        path = filedialog.askdirectory(parent=self, initialdir=self._config.get("output_dir"))
        if path:
            self._config.set("output_dir", path)
            self.refresh_destination()
            self._toast("Download folder saved; queued jobs keep their destination")

    def _open_destination(self):
        try:
            os.startfile(os.path.normpath(self._config.get("output_dir")))
        except OSError as error:
            show_details(self, "Folder unavailable", str(error))

    def _toast(self, text):
        top = self.winfo_toplevel()
        if hasattr(top, "show_toast"):
            top.show_toast(text)

    def _post(self, fn, *args):
        if not self._closing:
            try:
                self.after(0, lambda: fn(*args) if not self._closing else None)
            except RuntimeError:
                pass

    def _url_changed(self, event=None):
        self._dl_btn.configure(state="normal" if self._metadata and self._url_entry.get().strip() == self._preview_url else "disabled")

    def _paste_url(self):
        try:
            value = self.clipboard_get().strip()
            self._url_entry.delete(0, "end")
            self._url_entry.insert(0, value)
            self._url_changed()
        except Exception:
            self._show_error("Could not read text from the clipboard.")

    def _show_error(self, message):
        self._error = redact_diagnostics(message)
        summary = self._error.splitlines()[0][:120] if self._error else "Request failed"
        self._error_label.configure(text=summary, text_color=COLORS["error"])
        self.error_row.grid(row=1, column=0, sticky="ew", padx=10, pady=8)

    def _fetch_metadata(self):
        if self._fetching:
            return
        url = self._url_entry.get().strip()
        if not valid_url(url):
            self._show_error("Enter a valid http or https media URL.")
            return
        self._request_id += 1
        request = self._request_id
        self._metadata, self._fetching = None, True
        self.preview.grid_remove()
        self.error_row.grid_remove()
        self._dl_btn.configure(state="disabled")
        self._fetch_btn.configure(text="Loading…", state="disabled")
        try:
            self._downloader.get_metadata(url,
                callback=lambda info: self._post(self._on_metadata, request, url, info),
                error_callback=lambda msg: self._post(self._metadata_error, request, msg),
                cookies_from_browser=self._cookies())
        except Exception as error:
            self._metadata_error(request, str(error))

    def _on_metadata(self, request, url, info):
        if request != self._request_id:
            return
        self._fetching = False
        self._fetch_btn.configure(text="Preview", state="normal")
        if url != self._url_entry.get().strip():
            return
        self._metadata, self._preview_url = info, url
        self._media_title.configure(text=info.get("title", "Untitled"))
        self._media_meta.configure(text=f"{info.get('uploader') or 'Unknown creator'} · {_format_duration(info.get('duration'))}")
        self._media_thumb.configure(image=None, text="Preview")
        self.preview.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(12, 0))
        self._dl_btn.configure(state="normal")
        if info.get("thumbnail"):
            self._downloader.download_thumbnail(info["thumbnail"], callback=lambda img: self._post(self._set_thumb, request, img))

    def _set_thumb(self, request, image):
        if request == self._request_id and image is not None:
            fitted = ImageOps.pad(image, (120, 72), color="#191D24")
            self._thumb_image = ctk.CTkImage(light_image=fitted, size=(120, 72))
            self._media_thumb.configure(text="", image=self._thumb_image)

    def _metadata_error(self, request, message):
        if request == self._request_id:
            self._fetching = False
            self._fetch_btn.configure(text="Preview", state="normal")
            self._show_error(message)

    def _cookies(self):
        value = self._config.get("cookies_browser", "none")
        return value if value and value != "none" else None

    def _batch_feedback(self):
        urls, invalid = parse_batch(self._batch_text.get("1.0", "end"))
        text = f"{len(urls)} valid links"
        if invalid:
            text += " · Fix line(s): " + ", ".join(map(str, invalid))
        self.batch_count.configure(text=text, text_color=COLORS["error" if invalid else "text_secondary"], wraplength=420)
        return urls, invalid

    def _download_all(self):
        urls, invalid = self._batch_feedback()
        if invalid or not urls:
            self._show_error("Fix the marked lines before adding this batch." if invalid else "Paste at least one media URL.")
            return
        self.error_row.grid_remove()
        for url in urls:
            self._enqueue(url, FORMAT_MAP[self._batch_format_menu.get()], batch=True)
        self._batch_text.delete("1.0", "end")
        self._batch_feedback()
        self._toast(f"Added {len(urls)} links to the queue")

    def _start_download(self):
        if self._metadata and self._preview_url == self._url_entry.get().strip():
            self._enqueue(self._metadata.get("webpage_url") or self._preview_url,
                          FORMAT_MAP[self._format_menu.get()], info=self._metadata)

    def _enqueue(self, url, fmt, batch=False, info=None):
        info = info or {}
        job = dict(url=url, fmt=fmt, batch=batch, title=info.get("title") or url,
                   site=info.get("extractor", ""), output_dir=self._config.get("output_dir", "."),
                   template=self._config.get("filename_template", "%(title)s.%(ext)s"), cookies=self._cookies(),
                   options={"impersonate": bool(info.get("_getrip_impersonate"))})
        item = DownloadItem(self._queue_frame, job, self._cancel_item, self._remove_item)
        item.pack(fill="x", pady=(0, 8))
        self._items.append(item)
        self._empty_queue.pack_forget()
        if batch:
            self._batch_pending.append(item)
            self._pump_batch()
        else:
            self._start_item(item)
        self._update_counts()
        return item

    def _pump_batch(self):
        while self._batch_active < self._BATCH_MAX and self._batch_pending and not self._closing:
            item = self._batch_pending.popleft()
            if item.status != "queued":
                continue
            item.slot_held = True
            self._batch_active += 1
            self._start_item(item)

    def _start_item(self, item):
        job = item.job
        item.set_state("downloading", "Starting… · Speed — · ETA —")
        try:
            item.task = self._downloader.download(job["url"], job["fmt"], job["output_dir"], job["template"],
                cookies_from_browser=job["cookies"],
                options=job.get("options"),
                on_progress=lambda p, s, e, t: self._post(self._progress, item, p, s, e, t),
                on_complete=lambda path: self._post(self._finish, item, "complete", path),
                on_error=lambda msg: self._post(self._finish, item, "failed", msg),
                on_cancelled=lambda: self._post(self._finish, item, "cancelled"))
        except Exception as error:
            self._finish(item, "failed", str(error))

    def _progress(self, item, percent, speed, eta, status):
        if item.status in TERMINAL or item.status == "cancelling":
            return
        if (status or "").lower() in ("merging", "converting", "processing", "finished"):
            item.set_state("processing", "Processing · Finalizing media…")
        else:
            item.set_state("downloading", f"Downloading · {percent:.0f}% · {speed or 'Speed —'} · ETA {eta or '—'}")
            item.progress.set(max(0, min(1, percent / 100)))
        self._update_counts()

    def _cancel_item(self, item):
        if item.status in TERMINAL or item.status == "cancelling":
            return
        if item.status == "queued":
            if item in self._batch_pending:
                self._batch_pending.remove(item)
            self._finish(item, "cancelled")
        elif item.task:
            item.set_state("cancelling", "Cancelling · Waiting for the worker to stop…")
            item.task.cancel()
        self._update_counts()

    def _finish(self, item, state, value=None):
        if item.status in TERMINAL:
            return
        if item.status == "cancelling":
            state = "cancelled"
        if state == "failed":
            item.error = redact_diagnostics(value)
            first_line = item.error.splitlines()[0][:110] if item.error else "Open Details for the full error"
            item.set_state(state, f"Failed · {first_line}")
        else:
            item.set_state(state)
        if state == "complete":
            job = item.job
            title = os.path.splitext(os.path.basename(value))[0] if job["batch"] and value else job["title"]
            item.title_label.configure(text=title)
            try:
                size = os.path.getsize(value) if value and os.path.isfile(value) else 0
                self._history.add(dict(title=title, url=job["url"], format=job["fmt"], filepath=value,
                                       filesize=size, date=datetime.now().isoformat(), site=job["site"]))
            except OSError as error:
                self._toast(f"Downloaded; history metadata unavailable: {error}")
        if item.slot_held:
            item.slot_held = False
            self._batch_active -= 1
        self._pump_batch()
        self._update_counts()

    def _update_counts(self):
        active = sum(item.status in ("downloading", "processing", "cancelling") for item in self._items)
        waiting = sum(item.status == "queued" for item in self._items)
        self.queue_label.configure(text=f"Queue · {active} active · {waiting} waiting")

    def _clear_completed(self):
        for item in self._items[:]:
            if item.status == "complete":
                self._remove_item(item)

    def _remove_item(self, item):
        if item.status not in TERMINAL:
            return
        self._items.remove(item)
        item.destroy()
        if not self._items:
            self._empty_queue.pack(fill="x", padx=12, pady=24)
        self._update_counts()

    def has_active_jobs(self):
        return any(item.status not in TERMINAL for item in self._items)

    def close(self):
        self._closing = True
        for item in self._items:
            if item.task and item.status not in TERMINAL:
                item.task.cancel()