import os
import subprocess
from tkinter import messagebox
import customtkinter as ctk
from ui.theme import COLORS
from ui.controls import Button, ScrollFrame, entry, label, show_details


def _format_size(nbytes):
    if not nbytes:
        return ""
    nbytes = float(nbytes)
    for unit in ("B", "KB", "MB", "GB"):
        if abs(nbytes) < 1024:
            return f"{nbytes:.1f} {unit}"
        nbytes /= 1024
    return f"{nbytes:.1f} TB"


class HistoryView(ctk.CTkFrame):
    def __init__(self, master, history, config, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self._history, self._config = history, config
        label(self, "History", 24, True).pack(fill="x", padx=24, pady=(18, 0))
        label(self, "Your completed downloads. Removing records never deletes files.", 12, secondary=True).pack(fill="x", padx=24, pady=(0, 12))
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=24, pady=(0, 12))
        self._search_entry = entry(top, placeholder_text="Search download titles…")
        self._search_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self._search_entry.bind("<KeyRelease>", lambda e: self.refresh())
        self.clear_button = Button(top, "Clear history…", width=130, command=self._clear_all)
        self.clear_button.pack(side="right")
        self._scroll = ScrollFrame(self, fg_color="transparent", corner_radius=0)
        self._scroll.pack(fill="both", expand=True, padx=20, pady=(0, 16))
        self._entry_widgets = []

    def refresh(self):
        for widget in self._entry_widgets:
            widget.destroy()
        self._entry_widgets.clear()
        query = self._search_entry.get().strip().lower()
        entries = [item for item in self._history.get_all() if query in item.get("title", "").lower()]
        if not entries:
            empty = label(self._scroll, "No matching downloads." if query else "Completed downloads will appear here.", 16, secondary=True)
            empty.pack(fill="x", padx=12, pady=24)
            self._entry_widgets.append(empty)
        for item in entries:
            self._add_entry_widget(item)

    def _add_entry_widget(self, item):
        card = ctk.CTkFrame(self._scroll, fg_color=COLORS["surface"], corner_radius=10, border_width=1, border_color=COLORS["border"])
        card.pack(fill="x", pady=(0, 8))
        self._entry_widgets.append(card)
        title = label(card, item.get("title", "Untitled"), bold=True, wraplength=420, justify="left")
        title.pack(fill="x", padx=16, pady=(12, 0))
        card.bind("<Configure>", lambda e: title.configure(wraplength=max(180, int(e.width / self._get_widget_scaling()) - 32)), add="+")
        parts = [str(item.get("site") or ""), str(item.get("format") or ""), str(item.get("date") or "")[:10], _format_size(item.get("filesize"))]
        label(card, " · ".join(p for p in parts if p), 12, secondary=True).pack(fill="x", padx=16, pady=(2, 8))
        actions = ctk.CTkFrame(card, fg_color="transparent")
        actions.pack(fill="x", padx=16, pady=(0, 12))
        path = item.get("filepath", "")
        Button(actions, "Open File", command=lambda: self._open(path, False)).pack(side="left", padx=(0, 8))
        Button(actions, "Open Folder", command=lambda: self._open(path, True)).pack(side="left", padx=(0, 8))
        Button(actions, "Remove record", width=130, command=lambda: self._remove_one(item)).pack(side="right")

    def _open(self, path, folder):
        try:
            if not path or not os.path.exists(path):
                show_details(self, "File not found", "The file may have been moved or removed. This history record has been kept.")
            else:
                norm = os.path.normpath(path)
                if folder:
                    subprocess.Popen(["explorer", "/select,", norm])
                else:
                    os.startfile(norm)
        except OSError as error:
            show_details(self, "Could not open file", str(error))

    def _clear_all(self):
        if messagebox.askyesno("Clear history?", "Remove all history records?\nDownloaded files will not be deleted.", parent=self, default="no"):
            self._history.clear()
            self.refresh()
        self.clear_button.focus_set()

    def _remove_one(self, item):
        self._history.remove_entry(item)
        self.refresh()
        self._search_entry.focus_set()