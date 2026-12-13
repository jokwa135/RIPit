"""Native desktop regression tests. All app data and network work are faked."""
import ctypes
import importlib.metadata
import os
from pathlib import Path
import unittest
import tkinter.font as tkfont
from unittest.mock import patch
import customtkinter as ctk
from PIL import ImageGrab
from ui.app_window import AppWindow
from ui.download_view import FORMAT_MAP, parse_batch, valid_url
from ui.settings_view import valid_template
from ui.controls import redact_diagnostics, show_details
from ui import theme


class MemoryConfig:
    def __init__(self):
        self.values = dict(theme="dark", accent="cyan", backdrop="graphite", default_format="best",
                           output_dir="D:/Programs/yt-dlp/getrip/QA downloads", filename_template="%(title)s.%(ext)s", cookies_browser="none")

    def get(self, key, default=None):
        return self.values.get(key, default)

    def set(self, key, value):
        self.values[key] = value


class MemoryHistory:
    def __init__(self):
        self.items = []

    def get_all(self):
        return self.items

    def add(self, item):
        self.items.insert(0, item)

    def clear(self):
        self.items.clear()

    def remove_entry(self, item):
        self.items.remove(item)
        return True


class FakeTask:
    def __init__(self):
        self.cancelled = False

    def cancel(self):
        self.cancelled = True


class FakeDownloader:
    def __init__(self):
        self.calls = []
        self.metadata_calls = []

    def download(self, *args, **kwargs):
        task = FakeTask()
        self.calls.append((args, kwargs, task))
        return task

    def get_metadata(self, url, **kwargs):
        self.metadata_calls.append((url, kwargs))

    def download_thumbnail(self, *args, **kwargs):
        raise AssertionError("No thumbnail network requests in QA")


class StartupLifecycleTests(unittest.TestCase):
    def test_direct_mainloop_reveals_native_window_without_update(self):
        app = AppWindow(config=MemoryConfig(), history=MemoryHistory(), downloader=FakeDownloader())
        observed = []
        callback_errors = []
        app.report_callback_exception = lambda *args: callback_errors.append(args)

        def inspect():
            hwnd = ctypes.windll.user32.GetParent(app.winfo_id())
            observed.append((app.state(), bool(app.winfo_ismapped()),
                             bool(ctypes.windll.user32.IsWindowVisible(hwnd))))
            app.quit()

        try:
            app.after(500, inspect)
            app.mainloop()  # Deliberately no update() before production startup.
            self.assertEqual(observed, [("normal", True, True)])
            self.assertEqual(callback_errors, [])
        finally:
            app.destroy()


class RedesignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        print("TOOLCHAIN", {name: importlib.metadata.version(name) for name in ("customtkinter", "Pillow", "pyinstaller")})
        import struct
        from core.paths import asset_path
        data = asset_path("GoldmanUI-Regular.ttf").read_bytes()
        for idx in range(struct.unpack_from(">H", data, 4)[0]):
            tag, checksum, offset, size = struct.unpack_from(">4sIII", data, 12 + idx * 16)
            if tag == b"name":
                table = data[offset:offset + size]
                count, start = struct.unpack_from(">HH", table, 2)
                names = set()
                for n in range(count):
                    platform, encoding, language, name, length, pos = struct.unpack_from(">6H", table, 6 + n * 12)
                    if name in (1, 4, 6) and platform == 3:
                        names.add(table[start + pos:start + pos + length].decode("utf-16-be"))
                print("BUNDLED_FONT_NAMES", sorted(names))
        print("SESSION", {key: os.environ[key] for key in ("HERMES_SESSION_ID", "SESSION_ID", "HERMES_RUN_ID") if key in os.environ})
        cls.config, cls.history, cls.downloader = MemoryConfig(), MemoryHistory(), FakeDownloader()
        cls.app = AppWindow(config=cls.config, history=cls.history, downloader=cls.downloader)
        cls.callback_errors = []
        cls.app.report_callback_exception = lambda *args: cls.callback_errors.append(args)
        cls.app.geometry("960x680+40+40")
        cls.app.update()
        cls._watchdog_id = cls.app.after(60000, cls.app.destroy)  # bounded even if a modal test goes wrong

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "_watchdog_id", None):
            try:
                cls.app.after_cancel(cls._watchdog_id)
            except Exception:
                pass
        if cls.app.winfo_exists():
            cls.app.destroy()
        if cls.callback_errors:
            raise AssertionError(cls.callback_errors)

    def setUp(self):
        self.view = self.app._views["downloads"]
        for item in self.view._items[:]:
            self.view._finish(item, "cancelled")
        for item in self.view._items[:]:
            self.view._remove_item(item)
        self.downloader.calls.clear()
        self.history.clear()
        self.app.show_view("downloads")
        self.view.set_mode(False)
        self.app.update()

    def enqueue(self, count=5):
        return [self.view._enqueue(f"https://example.com/qa/{n}", "best", batch=True) for n in range(count)]

    def test_01_three_slots_pending_cancel_and_duplicate_callback(self):
        items = self.enqueue()
        self.assertEqual(len(self.downloader.calls), 3)
        self.assertEqual(self.view._batch_active, 3)
        self.view._cancel_item(items[3])
        self.assertEqual(items[3].status, "cancelled")
        self.assertEqual(len(self.downloader.calls), 3)
        self.view._cancel_item(items[0])
        self.assertEqual(items[0].status, "cancelling")
        self.assertEqual(self.view._batch_active, 3)
        self.downloader.calls[0][1]["on_cancelled"]()
        self.app.update()
        self.assertEqual(items[0].status, "cancelled")
        self.assertEqual(len(self.downloader.calls), 4)
        self.assertEqual(self.view._batch_active, 3)
        self.view._finish(items[0], "complete", None)
        self.assertEqual(self.history.items, [])
        self.assertEqual(self.view._batch_active, 3)
        self.assertNotIn(items[3].job["url"], [call[0][0] for call in self.downloader.calls])

    def test_02_terminal_states_clear_success_only(self):
        items = self.enqueue(3)
        self.view._finish(items[0], "complete", None)
        self.view._finish(items[1], "failed", "Long diagnostic " * 100)
        self.view._finish(items[2], "cancelled")
        self.view._clear_completed()
        self.assertEqual(self.view._items, items[1:])
        self.assertGreater(len(items[1].error), 1000)
        self.assertEqual(items[2].status_label.cget("text_color"), theme.COLORS["text_secondary"])
        self.assertEqual(len(self.history.items), 1)

    def test_03_processing_and_late_progress(self):
        item = self.enqueue(1)[0]
        self.view._progress(item, 100, "", "", "processing")
        self.assertEqual(item.status, "processing")
        self.assertEqual(self.history.items, [])
        self.view._cancel_item(item)
        self.view._progress(item, 20, "1 MiB/s", "2s", "downloading")
        self.assertEqual(item.status, "cancelling")

    def test_04_batch_validation_and_presets(self):
        self.assertEqual(len(FORMAT_MAP), 6)
        self.assertEqual(parse_batch("https://example.com/a\n\nnot a url\nhttps://example.com/b"), (["https://example.com/a", "https://example.com/b"], [3]))
        self.assertFalse(valid_url("https://"))
        self.view._batch_text.delete("1.0", "end")
        self.view._batch_text.insert("1.0", "https://example.com/a\nbad")
        self.view._download_all()
        self.assertEqual(self.downloader.calls, [])
        self.assertIn("bad", self.view._batch_text.get("1.0", "end"))

    def test_05_cookies_off_and_destination_snapshot(self):
        items = self.enqueue(4)
        self.assertIsNone(self.downloader.calls[0][1]["cookies_from_browser"])
        previous = self.config.get("output_dir")
        self.config.set("output_dir", "D:/Programs/yt-dlp/getrip/another QA folder")
        self.view._finish(items[0], "cancelled")
        self.assertEqual(self.downloader.calls[-1][0][2], previous)
        self.config.set("output_dir", previous)

    def test_06_stale_preview_does_not_enable_download(self):
        self.view._url_entry.delete(0, "end")
        self.view._url_entry.insert(0, "https://example.com/original")
        self.view._fetch_metadata()
        self.view._url_entry.delete(0, "end")
        self.view._url_entry.insert(0, "https://example.com/changed")
        self.view._on_metadata(self.view._request_id, "https://example.com/original", {"title": "Stale"})
        self.assertEqual(self.view._dl_btn.cget("state"), "disabled")

    def test_07_history_confirmation_and_search(self):
        history = self.app._views["history"]
        self.history.add(dict(title="QA sample", format="best", date="2026-01-01", filepath=""))
        with patch("ui.history_view.messagebox.askyesno", return_value=False):
            history._clear_all()
        self.assertEqual(len(self.history.items), 1)
        with patch("ui.history_view.messagebox.askyesno", return_value=True) as confirm:
            history._clear_all()
            self.assertIn("will not be deleted", confirm.call_args.args[1])
        self.assertEqual(self.history.items, [])
        history._search_entry.insert(0, "no matches")
        history.refresh()
        self.assertEqual(history._entry_widgets[0].cget("text"), "No matching downloads.")
        history._search_entry.delete(0, "end")

    def test_08_settings_validation_preserves_previous(self):
        settings = self.app._views["settings"]
        old = self.config.get("filename_template")
        settings._tpl_entry.delete(0, "end")
        settings._tpl_entry.insert(0, "%(broken")
        settings._save_template()
        self.assertEqual(self.config.get("filename_template"), old)
        self.assertTrue(valid_template("%(uploader)s/%(title).100s.%(ext)s"))
        self.assertTrue(valid_template("100%%_%(title)s.%(ext)s"))
        settings.refresh_values()

    def test_09_keyboard_button_and_dropdown(self):
        self.app.lift()
        self.app.attributes("-topmost", True)
        self.app.focus_force()
        self.app.update()
        self.app.attributes("-topmost", False)
        self.view.batch_btn.focus_set()
        self.app.update()
        self.assertTrue(self.view.batch_btn.focused)
        self.view.batch_btn._canvas.event_generate("<space>")
        self.app.update()
        self.assertTrue(self.view._batch_open)
        combo = self.view._batch_format_menu.combo
        combo.focus_set()
        self.app.update()
        combo.event_generate("<Down>")
        self.app.update()
        self.assertEqual(combo.get(), "1080p")
        combo.set("Best Quality")

    def test_10_palette_contrast_and_saved_choices(self):
        for accent in theme.ACCENT_NAMES:
            theme.apply(accent=accent)
            for mode in (0, 1):
                for role in ("accent", "accent_hover", "accent_pressed"):
                    a = theme._luminance(theme.COLORS["accent_text"][mode])
                    b = theme._luminance(theme.COLORS[role][mode])
                    self.assertGreaterEqual((max(a, b) + .05) / (min(a, b) + .05), 4.5, (accent, mode, role))
        self.config.set("accent", "magenta")
        self.config.set("backdrop", "plum_ink")
        self.app.reapply_theme(accent="magenta", backdrop="plum_ink")
        self.assertEqual(self.config.get("accent"), "magenta")
        self.app.reapply_theme(accent="cyan", backdrop="graphite")

    def test_11_details_redaction_and_dialog(self):
        raw = "https://user:secret@example.com/video?token=secret\nCookie: private\n" + "Diagnostic " * 200
        safe = redact_diagnostics(raw)
        self.assertNotIn("secret", safe)
        self.assertNotIn("private", safe)
        window = show_details(self.app, "QA details", raw)
        self.app.update()
        window.destroy()

    def test_12_native_layout_and_captures(self):
        capture = os.environ.get("GETRIP_CAPTURE") == "1"
        folder = Path("D:/Programs/yt-dlp/getrip/qa-captures")
        if capture:
            folder.mkdir(exist_ok=True)
        items = self.enqueue(4)
        items[0].title_label.configure(text="QA fixture · Northern lights — field recording")
        self.view._progress(items[0], 42, "3.4 MiB/s", "00:18", "downloading")
        self.view._progress(items[1], 100, "", "", "processing")
        self.view._finish(items[2], "failed", "QA fixture: connection interrupted. Try this URL again.\n" + "Detailed diagnostics. " * 40)
        self.view._url_entry.delete(0, "end")
        self.view._url_entry.insert(0, "https://example.com/qa-preview")
        self.view._on_metadata(self.view._request_id, "https://example.com/qa-preview", dict(title="QA fixture · Northern lights in motion", uploader="Example creator", duration=184))
        self.history.add(dict(title="QA fixture · Northern lights — field recording", format="1080p", date="2026-01-01", site="Example", filesize=12500000, filepath="D:/Programs/yt-dlp/getrip/QA downloads/synthetic.mp4"))
        self.app._views["settings"]._feedback("Changes save automatically. Existing jobs keep their settings.")
        for size, mode, name in (("960x680", "dark", "downloads"), ("800x500", "dark", "downloads"), ("960x680", "dark", "settings"), ("800x500", "light", "settings"), ("960x680", "dark", "history"), ("960x680", "light", "history")):
            self.app.geometry(size + "+40+40")
            self.app.set_mode(mode)
            self.app.show_view(name)
            self.app.update()
            if name == "downloads":
                queue_height = self.view._queue_frame._parent_canvas.winfo_height()
                print("QUEUE_VIEWPORT", size, queue_height)
                self.assertGreater(queue_height, 110)
                self.assertLess(self.view._destination.winfo_rooty(), self.app.winfo_rooty() + self.app.winfo_height())
            for child in self.app._sidebar.winfo_children():
                if child.winfo_ismapped():
                    self.assertLessEqual(child.winfo_rooty() + child.winfo_height(), self.app.winfo_rooty() + self.app.winfo_height())
            if name == "settings":
                settings = self.app._views[name]
                self.assertGreater(settings.scroll.winfo_height(), settings.scroll._parent_canvas.winfo_height())
            if capture:
                ctypes.windll.dwmapi.DwmFlush()
                hwnd = ctypes.windll.user32.GetParent(self.app.winfo_id())
                image = ImageGrab.grab(window=hwnd)
                self.assertGreater(image.width, 700)
                path = folder / f"{name}-{size}-{mode}.png"
                image.save(path)
                print("NATIVE_CAPTURE", path, image.size)
        self.app.geometry("960x680+40+40")
        self.app.set_mode("dark")
        self.app.show_view("downloads")
        self.assertEqual(self.callback_errors, [])

    def test_13_functional_and_inherited_fonts(self):
        for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
            self.assertEqual(tkfont.nametofont(name, root=self.app).cget("family"), "Tahoma")
        for native in (self.view.queue_label._label, self.view._url_entry._entry,
                       self.view._fetch_btn._text_label, self.view._batch_text._textbox,
                       self.view._format_menu.combo):
            actual = tkfont.Font(root=self.app, font=native.cget("font")).actual()
            self.assertEqual(actual["family"], "Tahoma")
        self.assertEqual(theme.BRAND_FONT_FAMILY, "GoldmanUI")

    def test_14_scaling_keyboard_and_focus_reveal(self):
        try:
            ctk.set_widget_scaling(1.25)
            ctk.set_window_scaling(1.25)
            self.app.geometry("800x500+40+40")
            self.app.update()
            self.assertGreater(self.view._queue_frame._parent_canvas.winfo_height(), 110 * 1.25)
            combo = self.view._format_menu.combo
            self.assertEqual(int(self.app.tk.splitlist(combo.cget("font"))[1]), -18)
            self.app.focus_force()
            self.app.show_view("settings")
            settings = self.app._views["settings"]
            settings._cookie_menu.focus_set()
            self.app.update()
            self.assertGreater(settings.scroll._parent_canvas.yview()[0], 0)
            self.app.event_generate("<Control-l>")
            self.app.update()
            self.assertEqual(self.app._current_view, "downloads")
            self.assertEqual(self.app.focus_get(), self.view._url_entry._entry)
            self.view.set_mode(True)
            self.view._batch_text.focus_set()
            self.app.update()
            self.view._batch_text._textbox.event_generate("<Tab>")
            self.app.update()
            self.assertNotEqual(self.app.focus_get(), self.view._batch_text._textbox)
            self.view._batch_text.focus_set()
            self.app.update()
            self.view._batch_text._textbox.event_generate("<Shift-Tab>")
            self.app.update()
            self.assertNotEqual(self.app.focus_get(), self.view._batch_text._textbox)
            self.view._download_all_btn.focus_set()
            self.app.update()
            self.assertGreater(self.view.composer._parent_canvas.yview()[0], 0)
            if os.environ.get("GETRIP_CAPTURE") == "1":
                ctypes.windll.dwmapi.DwmFlush()
                hwnd = ctypes.windll.user32.GetParent(self.app.winfo_id())
                path = Path("D:/Programs/yt-dlp/getrip/qa-captures/batch-800x500-dark-scale125.png")
                image = ImageGrab.grab(window=hwnd)
                image.save(path)
                print("NATIVE_CAPTURE", path, image.size)
        finally:
            ctk.set_widget_scaling(1)
            ctk.set_window_scaling(1)
            self.app.geometry("960x680+40+40")
            self.view.set_mode(False)
            self.app.update()


if __name__ == "__main__":
    unittest.main()
