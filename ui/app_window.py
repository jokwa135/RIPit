import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox
import webbrowser
import customtkinter as ctk
from PIL import Image
from core.config import Config, History, GITHUB_REPO_URL
from core.downloader import Downloader
from core.paths import asset_path
from ui import theme
from ui.theme import COLORS, BRAND_FONT_FAMILY, FONT_FAMILY
from ui.controls import Button, label, refresh_controls
from ui.download_view import DownloadView
from ui.history_view import HistoryView
from ui.settings_view import SettingsView


class AppWindow(ctk.CTk):
    def __init__(self, config=None, history=None, downloader=None):
        super().__init__()
        self.withdraw()
        # Explicit CTk tuples do not fix inherited ttk popup / Tk dialog fonts.
        # Change this interpreter only, never the user's Windows substitutions.
        for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont",
                     "TkCaptionFont", "TkSmallCaptionFont", "TkIconFont", "TkTooltipFont"):
            tkfont.nametofont(name, root=self).configure(family=FONT_FAMILY)
        # Dependency injection allows native QA without opening personal data.
        self.config = config if config is not None else Config()
        self.history = history if history is not None else History()
        self.downloader = downloader if downloader is not None else Downloader()
        theme.apply(self.config.get("accent"), self.config.get("backdrop"))
        ctk.set_appearance_mode(self.config.get("theme", "dark"))
        self.title("GetRip")
        self.geometry("960x680")
        self.minsize(800, 500)
        self.configure(fg_color=COLORS["bg"])
        icon = asset_path("getrip-icon-polished.ico")
        if icon.exists():
            self.iconbitmap(str(icon))
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._sidebar = ctk.CTkFrame(self, width=176, corner_radius=0, fg_color=COLORS["sidebar"])
        self._sidebar.grid(row=0, column=0, sticky="ns")
        self._sidebar.pack_propagate(False)
        brand = ctk.CTkFrame(self._sidebar, fg_color="transparent")
        brand.pack(fill="x", padx=16, pady=(24, 28))
        image_path = asset_path("getrip-icon-polished-transparent.png")
        if image_path.exists():
            with Image.open(image_path) as image:
                self._brand_image = ctk.CTkImage(light_image=image.copy(), size=(30, 30))
            ctk.CTkLabel(brand, text="", image=self._brand_image, width=30).pack(side="left", padx=(0, 8))
        ctk.CTkLabel(brand, text="GetRip", font=(BRAND_FONT_FAMILY, 20), text_color=COLORS["text"]).pack(side="left")
        self._nav_buttons = {}
        for name in ("downloads", "history", "settings"):
            button = Button(self._sidebar, name.title(), anchor="w", command=lambda n=name: self.show_view(n))
            button.pack(fill="x", padx=12, pady=4)
            self._nav_buttons[name] = button
        ctk.CTkFrame(self._sidebar, height=1, fg_color="transparent").pack(fill="both", expand=True)
        self._theme_button = Button(self._sidebar, "Appearance", command=self.toggle_theme)
        self._theme_button.pack(fill="x", padx=12, pady=4)
        Button(self._sidebar, "GitHub ↗", command=lambda: webbrowser.open(GITHUB_REPO_URL)).pack(fill="x", padx=12, pady=(4, 8))
        label(self._sidebar, "by J.S.", 12, secondary=True).pack(anchor="w", padx=20, pady=(0, 16))
        self._content = ctk.CTkFrame(self, fg_color=COLORS["bg"], corner_radius=0)
        self._content.grid(row=0, column=1, sticky="nsew")
        self._content.grid_columnconfigure(0, weight=1)
        self._content.grid_rowconfigure(0, weight=1)
        self._views = {
            "downloads": DownloadView(self._content, self.downloader, self.config, self.history),
            "history": HistoryView(self._content, self.history, self.config),
            "settings": SettingsView(self._content, self.config, downloader=self.downloader),
        }
        for view in self._views.values():
            view.grid(row=0, column=0, sticky="nsew")
        self._toast_label = label(self._content, "", 12, fg_color=COLORS["surface"], corner_radius=8, padx=16, pady=8)
        self._toast_after = None
        self.bind("<Control-l>", self._focus_url)
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.show_view("downloads")
        # Finish CTk's initial window lifecycle while the assembled root is
        # still withdrawn. Otherwise its first mainloop() titlebar pass hides
        # the root again, unlike tests that already called update().
        self.update()
        self.deiconify()

    def _focus_url(self, event=None):
        self.show_view("downloads")
        view = self._views["downloads"]
        view.set_mode(False)
        view._url_entry.focus_set()
        return "break"

    def show_view(self, name):
        for view in self._views.values():
            view.grid_remove()
        self._views[name].grid()
        self._current_view = name
        if name == "history":
            self._views[name].refresh()
        elif name == "downloads":
            self._views[name].refresh_destination()
        elif name == "settings":
            self._views[name].refresh_values()
        for key, button in self._nav_buttons.items():
            button.selected = key == name
            button.refresh_theme()

    def toggle_theme(self):
        mode = "light" if ctk.get_appearance_mode().lower() == "dark" else "dark"
        self.set_mode(mode)

    def set_mode(self, mode):
        self.config.set("theme", mode)
        ctk.set_appearance_mode(mode)
        self._repaint()
        self._views["settings"].refresh_values()

    def reapply_theme(self, accent=None, backdrop=None):
        theme.apply(accent, backdrop)
        if accent:
            self.config.set("accent", accent)
        if backdrop:
            self.config.set("backdrop", backdrop)
        self._repaint()

    def _repaint(self):
        # Repaint live color-list roles even when only the palette changed.
        def draw(parent):
            if hasattr(parent, "_draw"):
                parent._draw()
            for child in parent.winfo_children():
                draw(child)
        self.configure(fg_color=COLORS["bg"])
        draw(self._sidebar)
        draw(self._content)
        refresh_controls(self)

    def show_toast(self, message, duration_ms=2600):
        if self._toast_after:
            self.after_cancel(self._toast_after)
        self._toast_label.configure(text=message, wraplength=440)
        self._toast_label.place(relx=1, rely=1, x=-24, y=-16, anchor="se")
        self._toast_label.lift()
        self._toast_after = self.after(duration_ms, self._hide_toast)

    def _hide_toast(self):
        self._toast_label.place_forget()
        self._toast_after = None

    def _close(self):
        view = self._views["downloads"]
        if view.has_active_jobs():
            messagebox.showinfo("Downloads in progress", "Cancel active downloads and wait for them to stop before closing GetRip.", parent=self)
            return
        view.close()
        self.destroy()

    def destroy(self):
        if hasattr(self, "_views"):
            self._views["downloads"].close()
        if getattr(self, "_toast_after", None):
            self.after_cancel(self._toast_after)
        super().destroy()