"""Shared desktop controls with deliberate keyboard and focus behavior."""
import re
from tkinter import ttk
import customtkinter as ctk
from ui.theme import COLORS, FONT_FAMILY


def color(role):
    value = COLORS[role]
    return value[ctk.get_appearance_mode().lower() == "dark"]


def refresh_controls(parent):
    for child in parent.winfo_children():
        if hasattr(child, "refresh_theme"):
            child.refresh_theme()
        refresh_controls(child)


class Button(ctk.CTkButton):
    def __init__(self, master, text, command=None, primary=False, width=100, height=40, **kwargs):
        self.primary = primary
        self.selected = False
        self.focused = False
        super().__init__(master, text=text, command=command, width=width, height=height,
                         font=(FONT_FAMILY, 14), corner_radius=8, border_width=2, **kwargs)
        self._canvas.configure(takefocus=1)
        self._canvas.bind("<FocusIn>", lambda e: self._focus(True), add="+")
        self._canvas.bind("<FocusOut>", lambda e: self._focus(False), add="+")
        for key in ("<Return>", "<space>"):
            self._canvas.bind(key, self._activate, add="+")
        self.refresh_theme()

    def _activate(self, event):
        self.invoke()
        return "break"

    def _focus(self, active):
        self.focused = active
        self.refresh_theme()

    def focus_set(self):
        self._canvas.focus_set()

    def refresh_theme(self):
        self.configure(fg_color=COLORS["accent"] if self.primary else COLORS["surface_hover" if self.selected else "surface"],
                       hover_color=COLORS["accent_hover"] if self.primary else COLORS["surface_hover"],
                       text_color=COLORS["accent_text"] if self.primary else COLORS["text"],
                       border_color=COLORS["focus"] if self.focused else COLORS["accent"] if self.primary or self.selected else COLORS["border"])


class Dropdown(ctk.CTkFrame):
    """ttk provides arrow selection, type-ahead, Alt+Down and Escape."""
    def __init__(self, master, values, command=None, width=190, **kwargs):
        super().__init__(master, width=width, height=40, fg_color="transparent", **kwargs)
        self.pack_propagate(False)
        self.grid_propagate(False)
        self.command = command
        self.style = ttk.Style(self)
        self.style_name = f"GetRip{id(self)}.TCombobox"
        self.combo = ttk.Combobox(self, values=values, state="readonly", takefocus=True,
                                 font=(FONT_FAMILY, -14), style=self.style_name)
        self.combo.pack(fill="both", expand=True, padx=2, pady=2)
        self.combo.set(values[0] if values else "")
        self.combo.bind("<<ComboboxSelected>>", lambda e: self.command(self.get()) if self.command else None)
        self.combo.bind("<Down>", lambda e: self._step(1))
        self.combo.bind("<Up>", lambda e: self._step(-1))
        self.refresh_theme()

    def _step(self, step):
        values = self.combo.cget("values")
        if values:
            self.combo.current(max(0, min(len(values) - 1, self.combo.current() + step)))
            self.combo.event_generate("<<ComboboxSelected>>")
        return "break"

    def get(self):
        return self.combo.get()

    def set(self, value):
        self.combo.set(value)

    def focus_set(self):
        self.combo.focus_set()

    def _set_scaling(self, *args, **kwargs):
        super()._set_scaling(*args, **kwargs)
        if hasattr(self, "combo"):
            self.combo.configure(font=(FONT_FAMILY, -round(14 * self._get_widget_scaling())))
            self.refresh_theme()

    def refresh_theme(self):
        if self.style.theme_use() != "clam":
            self.style.theme_use("clam")
        self.style.configure(self.style_name, fieldbackground=color("input_bg"),
                             background=color("surface"), foreground=color("text"),
                             arrowcolor=color("text"), bordercolor=color("border"),
                             lightcolor=color("border"), darkcolor=color("border"), padding=6)
        self.style.map(self.style_name, fieldbackground=[("readonly", color("input_bg"))],
                       foreground=[("readonly", color("text"))], bordercolor=[("focus", color("focus"))],
                       selectbackground=[("readonly", color("input_bg"))],
                       selectforeground=[("readonly", color("text"))])
        for key, role in (("background", "surface"), ("foreground", "text"),
                          ("selectBackground", "accent"), ("selectForeground", "accent_text")):
            self.combo.option_add("*TCombobox*Listbox." + key, color(role))
        self.combo.option_add("*TCombobox*Listbox.font", (FONT_FAMILY, -round(14 * self._get_widget_scaling())))


def entry(master, **kwargs):
    field = ctk.CTkEntry(master, height=40, font=(FONT_FAMILY, 14), fg_color=COLORS["input_bg"],
                        text_color=COLORS["text"], border_color=COLORS["border"], border_width=2, **kwargs)
    field.bind("<FocusIn>", lambda e: field.configure(border_color=COLORS["focus"]), add="+")
    field.bind("<FocusOut>", lambda e: field.configure(border_color=COLORS["border"]), add="+")
    return field


def label(master, text, size=14, bold=False, secondary=False, **kwargs):
    return ctk.CTkLabel(master, text=text, font=(FONT_FAMILY, size, "bold" if bold else "normal"),
                        text_color=COLORS["text_secondary" if secondary else "text"], anchor="w", **kwargs)


def redact_diagnostics(message):
    text = re.sub(r"(?im)^(.*(?:authorization|cookie|password|token)\s*[:=]).*$", r"\1 [redacted]", str(message))
    text = re.sub(r"(https?://)[^\s/@]+:[^\s/@]+@", r"\1[redacted]@", text)
    return re.sub(r"(https?://[^\s?#]+)[?#][^\s]*", r"\1?[redacted]", text)


def show_details(parent, title, message):
    try:
        previous = parent.focus_get()
    except KeyError:
        previous = None  # ttk popup listboxes are Tcl widgets, not Python objects.
    window = ctk.CTkToplevel(parent)
    window.title(title)
    window.geometry("620x380")
    window.minsize(400, 240)
    window.transient(parent.winfo_toplevel())
    window.configure(fg_color=COLORS["bg"])
    label(window, title, 20, True).pack(fill="x", padx=20, pady=(16, 8))
    text = ctk.CTkTextbox(window, wrap="word", font=(FONT_FAMILY, 14),
                          fg_color=COLORS["surface"], text_color=COLORS["text"])
    text.pack(fill="both", expand=True, padx=20, pady=8)
    safe_message = redact_diagnostics(message)
    text.insert("1.0", safe_message)
    text.configure(state="disabled")
    actions = ctk.CTkFrame(window, fg_color="transparent")
    actions.pack(fill="x", padx=20, pady=(4, 16))

    def close():
        window.grab_release()
        window.destroy()
        if previous and previous.winfo_exists():
            previous.focus_set()

    def copy():
        window.clipboard_clear()
        window.clipboard_append(safe_message)

    Button(actions, "Copy details", command=copy).pack(side="left")
    Button(actions, "Close", command=close).pack(side="right")
    window.protocol("WM_DELETE_WINDOW", close)
    window.bind("<Escape>", lambda e: close())
    window.update_idletasks()
    window.grab_set()
    text.focus_set()
    return window


class ScrollFrame(ctk.CTkScrollableFrame):
    """Keep keyboard-focused children in view as well as mouse scrolling."""
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self._destroyed = False
        self._focus_binding = self.winfo_toplevel().bind("<FocusIn>", self._reveal, add="+")

    def _reveal(self, event):
        if self._destroyed or not self.winfo_exists():
            return
        widget = event.widget
        if not str(widget).startswith(str(self) + "."):
            return
        canvas = self._parent_canvas
        y = widget.winfo_rooty() - self.winfo_rooty()
        height = max(1, self.winfo_height())
        top = canvas.canvasy(0)
        bottom = top + canvas.winfo_height()
        if y < top:
            canvas.yview_moveto(max(0, y - 8) / height)
        elif y + widget.winfo_height() > bottom:
            canvas.yview_moveto((y + widget.winfo_height() - canvas.winfo_height() + 8) / height)

    def destroy(self):
        self._destroyed = True
        super().destroy()
