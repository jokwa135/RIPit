import customtkinter as ctk
import tkinter as tk
import tkinter.font as tkfont
import math
from PIL import Image, ImageDraw, ImageTk

from ui.theme import (
    BRAND_FONT_FAMILY,
    COLORS,
    FONT_FAMILY,
    GRADIENT_DARK,
    GRADIENT_LIGHT,
    PUSH_BG,
    PUSH_TEXT,
    RADIUS_BUTTON,
)
from core.paths import asset_path
from PIL import ImageFont


# -- helpers ----------------------------------------------------------------

def _mode_idx():
    return 1 if ctk.get_appearance_mode().lower() == "dark" else 0


def _color(value):
    if isinstance(value, (list, tuple)):
        return value[_mode_idx()]
    return value


def _hex_to_rgb(value):
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def _blend(a, b, amount):
    return tuple(int(a[i] * (1 - amount) + b[i] * amount) for i in range(3))


def _mode_gradient():
    return GRADIENT_DARK if ctk.get_appearance_mode().lower() == "dark" else GRADIENT_LIGHT


def make_pressable(button, normal_color=None, pressed_color=None):
    normal = normal_color or button.cget("fg_color")
    pressed = pressed_color or COLORS["accent_pressed"]

    def press(_event):
        try:
            button.configure(fg_color=pressed)
        except Exception:
            pass

    def release(_event):
        try:
            button.configure(fg_color=normal)
        except Exception:
            pass

    button.bind("<ButtonPress-1>", press, add="+")
    button.bind("<ButtonRelease-1>", release, add="+")
    button.bind("<Leave>", release, add="+")
    return button


def hide_scrollbar(scrollable):
    scrollbar = getattr(scrollable, "_scrollbar", None)
    if scrollbar is None:
        return
    try:
        scrollbar.grid_remove()
    except Exception:
        try:
            scrollbar.pack_forget()
        except Exception:
            pass


def refresh_widget_themes(parent):
    """Recursively calls refresh_theme() on all child widgets that support it."""
    for child in parent.winfo_children():
        if hasattr(child, "refresh_theme"):
            try:
                child.refresh_theme()
            except Exception:
                pass
        refresh_widget_themes(child)


# -- buttons ----------------------------------------------------------------

class GradientButton(ctk.CTkFrame):
    """Primary action button: gradient fill, crisp Tk text, cached surfaces,
    press depth, loading spinner, and a transient success state."""

    _surface_cache = {}

    def __init__(self, master, text, command=None, width=90, height=40,
                 font_size=14, bg_key="surface", **kwargs):
        super().__init__(master, width=width, height=height + 2, fg_color="transparent", **kwargs)
        self._text = text
        self._default_text = text
        self._command = command
        self._width = width
        self._height = height
        self._font_size = font_size
        self._bg_key = bg_key
        self._state = "normal"
        self._hover = False
        self._pressed = False
        self._pulsing = False
        self._pulse_frame = 0
        self._anim_id = None
        self._restore_after_id = None
        self._image_ref = None
        self.pack_propagate(False)
        self.grid_propagate(False)

        self._canvas = tk.Canvas(
            self,
            width=width,
            height=height + 2,
            bd=0,
            highlightthickness=0,
        )
        self._canvas.pack(fill="both", expand=True)
        for event, handler in (
            ("<Enter>", self._on_enter),
            ("<Leave>", self._on_leave),
            ("<ButtonPress-1>", self._on_press),
            ("<ButtonRelease-1>", self._on_release),
        ):
            self._canvas.bind(event, handler)
        self._redraw()

    def configure(self, **kwargs):
        dirty = False
        if "text" in kwargs:
            self._text = kwargs.pop("text")
            dirty = True
        if "state" in kwargs:
            self._state = kwargs.pop("state")
            dirty = True
        if "command" in kwargs:
            self._command = kwargs.pop("command")
        if kwargs:
            super().configure(**kwargs)
        if dirty:
            self._redraw()

    config = configure

    def cget(self, key):
        if key == "text":
            return self._text
        if key == "state":
            return self._state
        return super().cget(key)

    def refresh_theme(self):
        self._redraw()

    def set_success(self, text="Done"):
        if self._restore_after_id:
            try:
                self.after_cancel(self._restore_after_id)
            except Exception:
                pass
        self._pulsing = False
        self._text = text
        self._state = "success"
        self._redraw()
        self._restore_after_id = self.after(
            900, lambda: self.configure(text=self._default_text, state="normal"))

    def start_pulse(self):
        if self._pulsing:
            return
        self._pulsing = True
        self._pulse_frame = 0
        self._pulse()

    def stop_pulse(self):
        self._pulsing = False
        if self._anim_id:
            try:
                self.after_cancel(self._anim_id)
            except Exception:
                pass
            self._anim_id = None
        self._redraw()

    def _surface(self):
        mode = ctk.get_appearance_mode().lower()
        state = "disabled" if self._state == "disabled" else self._state
        visual = "pressed" if self._pressed else ("hover" if self._hover else state)
        key = (mode, visual, self._width, self._height, self._bg_key)
        cached = self._surface_cache.get(key)
        if cached is not None:
            return cached

        w, h = self._width, self._height
        scale = 2
        sw, sh = w * scale, (h + 2) * scale
        radius = RADIUS_BUTTON * scale
        depth = 2 * scale
        bg = _hex_to_rgb(_color(COLORS.get(self._bg_key, COLORS["surface"])))
        img = Image.new("RGB", (sw, sh), bg)
        draw = ImageDraw.Draw(img)

        top_y = 1 * scale if visual == "pressed" else 0
        if visual == "success":
            gradient = ("#4CD08A", "#34B978", "#4CD08A")
        elif visual == "disabled":
            gradient = ("#727A7E", "#5A6266", "#727A7E")
        else:
            gradient = _mode_gradient()
            if visual == "hover":
                gradient = tuple(f"#{min(255, int(c.lstrip('#')[0:2], 16) + 12):02x}"
                                 f"{min(255, int(c.lstrip('#')[2:4], 16) + 12):02x}"
                                 f"{min(255, int(c.lstrip('#')[4:6], 16) + 12):02x}" for c in gradient)

        shadow = "#141A1D" if mode == "dark" else "#A7AEA3"
        ring = "#E8DFF0" if mode == "dark" else "#F4DCE2"
        draw.rounded_rectangle((1 * scale, depth, sw - 1 * scale, (h + 2) * scale), radius=radius, fill=shadow)
        grad = Image.new("RGB", (w * scale, h * scale))
        gd = ImageDraw.Draw(grad)
        rgb = [_hex_to_rgb(c) for c in gradient]
        for x in range(w * scale):
            t = x / max(1, (w * scale - 1))
            if t < 0.5:
                local = t * 2
                c = _blend(rgb[0], rgb[1], local)
            else:
                local = (t - 0.5) * 2
                c = _blend(rgb[1], rgb[2], local)
            gd.line([(x, 0), (x, h * scale)], fill=c)
        mask = Image.new("L", (w * scale, h * scale), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, w * scale, h * scale), radius=radius, fill=255)
        img.paste(grad, (0, top_y), mask)
        draw.rounded_rectangle(
            (0, top_y, sw - 1, top_y + h * scale - 1),
            radius=radius,
            outline=ring,
            width=1 * scale,
        )
        photo = ImageTk.PhotoImage(img.resize((w, h + 2), Image.Resampling.LANCZOS))
        self._surface_cache[key] = photo
        return photo

    def _redraw(self):
        self._canvas.delete("all")
        bg = _color(COLORS.get(self._bg_key, COLORS["surface"]))
        self._canvas.configure(bg=bg)
        self._image_ref = self._surface()
        self._canvas.create_image(0, 0, image=self._image_ref, anchor="nw")
        top_offset = 1 if self._pressed else 0
        if self._pulsing:
            self._draw_spinner(18, self._height / 2 + top_offset)
            text_x = self._width / 2 + 10
        else:
            text_x = self._width / 2
        text_color = "#D0D3D4" if self._state == "disabled" else _color(COLORS["accent_text"])
        self._canvas.create_text(
            text_x,
            self._height / 2 + top_offset,
            text=self._text,
            fill=text_color,
            font=(FONT_FAMILY, self._font_size, "bold"),
            anchor="center",
        )

    def _draw_spinner(self, cx, cy):
        size = 14
        start = (self._pulse_frame * 35) % 360
        self._canvas.create_arc(
            cx - size / 2, cy - size / 2, cx + size / 2, cy + size / 2,
            start=start, extent=250, outline=_color(COLORS["accent_text"]), width=2, style="arc"
        )

    def _pulse(self):
        if not self._pulsing:
            return
        self._pulse_frame += 1
        self._redraw()
        self._anim_id = self.after(55, self._pulse)

    def _on_enter(self, _event):
        if self._state == "disabled" or self._pulsing:
            return
        self._hover = True
        self._redraw()

    def _on_leave(self, _event):
        self._hover = False
        self._pressed = False
        self._redraw()

    def _on_press(self, _event):
        if self._state == "disabled" or self._pulsing:
            return
        self._pressed = True
        self._redraw()

    def _on_release(self, event):
        was_pressed = self._pressed
        self._pressed = False
        self._redraw()
        if was_pressed and self._state != "disabled" and not self._pulsing and self._command:
            if 0 <= event.x <= self._width and 0 <= event.y <= self._height + 2:
                self._command()

    def destroy(self):
        if self._anim_id:
            try:
                self.after_cancel(self._anim_id)
            except Exception:
                pass
            self._anim_id = None
        if self._restore_after_id:
            try:
                self.after_cancel(self._restore_after_id)
            except Exception:
                pass
            self._restore_after_id = None
        super().destroy()


class PushButton(ctk.CTkFrame):
    """Secondary button: crisp text with restrained press depth."""

    def __init__(self, master, text, command=None, width=100, height=40,
                 style="neutral", font_size=13, bg_key="surface", **kwargs):
        super().__init__(master, width=width, height=height + 2, fg_color="transparent", **kwargs)
        self._text = text
        self._command = command
        self._width = width
        self._height = height
        self._style = style
        self._font_size = font_size
        self._bg_key = bg_key
        self._state = "normal"
        self.pack_propagate(False)
        self.grid_propagate(False)

        self._shadow = ctk.CTkFrame(self, width=width, height=height, corner_radius=RADIUS_BUTTON)
        self._shadow.place(x=0, y=2)
        self._button = ctk.CTkButton(
            self,
            text=text,
            width=width,
            height=height,
            command=self._invoke,
            font=(FONT_FAMILY, font_size, "bold"),
            corner_radius=RADIUS_BUTTON,
            border_width=1,
        )
        self._button.place(x=0, y=0)
        self._button.bind("<ButtonPress-1>", self._press, add="+")
        self._button.bind("<ButtonRelease-1>", self._release, add="+")
        self._button.bind("<Leave>", self._release, add="+")
        self.refresh_theme()

    def configure(self, **kwargs):
        if "text" in kwargs:
            self._text = kwargs.pop("text")
            self._button.configure(text=self._text)
        if "state" in kwargs:
            self._state = kwargs.pop("state")
            self._button.configure(state=self._state)
        if "command" in kwargs:
            self._command = kwargs.pop("command")
        if kwargs:
            super().configure(**kwargs)

    config = configure

    def cget(self, key):
        if key == "text":
            return self._text
        if key == "state":
            return self._state
        return super().cget(key)

    def refresh_theme(self):
        if self._style == "orange":
            fg = _color(COLORS["accent"])
            hover = _color(COLORS["accent_hover"])
            text = _color(COLORS["accent_ink"])
            shadow = _color(COLORS["accent_pressed"])
            border = _color(COLORS["accent_hover"])
        else:
            fg = _color(COLORS["input_bg"])
            hover = _color(COLORS["surface_hover"])
            text = _color(COLORS["text"])
            shadow = "#A7AEA3" if _mode_idx() == 0 else "#161D20"
            border = _color(COLORS["border"])
        self.configure(fg_color="transparent")
        self._shadow.configure(fg_color=shadow)
        self._button.configure(
            fg_color=fg,
            hover_color=hover,
            text_color=text,
            border_color=border,
        )

    def _invoke(self):
        if self._state != "disabled" and self._command:
            self._command()

    def _press(self, _event):
        if self._state == "disabled":
            return
        self._button.place_configure(y=2)

    def _release(self, _event):
        self._button.place_configure(y=0)


# -- progress ---------------------------------------------------------------

class BarberProgressBar(tk.Frame):
    """Progress bar with diagonal barber-pole animation during active downloads."""

    def __init__(self, master, height=12, corner_radius=6, **kwargs):
        bg_parent = _color(COLORS["surface"])

        super().__init__(master, height=height, bg=bg_parent, bd=0, highlightthickness=0, **kwargs)
        self._height = height
        self._radius = corner_radius
        self._value = 0.0
        self._tick = 0
        self._anim_id = None
        self._state = "normal"  # normal | downloading | complete | error

        self.pack_propagate(False)
        self.grid_propagate(False)

        self._canvas = tk.Canvas(
            self, height=height, highlightthickness=0, bd=0, bg=bg_parent
        )
        self._canvas.pack(fill="both", expand=True)
        self._canvas.bind("<Configure>", self._on_resize)

    def _on_resize(self, event):
        self._redraw()

    def refresh_theme(self):
        self._redraw()

    def set(self, value):
        self._value = max(0.0, min(1.0, value))
        self._redraw()

    def set_state(self, state):
        self._state = state
        if state == "downloading" and not self._anim_id:
            self._animate()
        elif state != "downloading" and self._anim_id:
            try:
                self.after_cancel(self._anim_id)
            except Exception:
                pass
            self._anim_id = None
        self._redraw()

    def _animate(self):
        if self._state != "downloading":
            self._anim_id = None
            return
        self._tick += 1
        self._redraw()
        self._anim_id = self.after(20, self._animate)

    def _redraw(self):
        self._canvas.delete("all")
        w = self.winfo_width()
        h = self._height
        if w <= 4:
            return

        bg_parent = _color(COLORS["surface"])
        self.configure(bg=bg_parent)
        self._canvas.configure(bg=bg_parent)

        bg_color = _color(COLORS["border"])

        if self._state == "complete":
            accent_color = _color(COLORS["success"])
        elif self._state == "error":
            accent_color = _color(COLORS["error"])
        else:
            accent_color = _color(COLORS["accent"])
        progress_w = int(w * self._value)

        img = Image.new("RGBA", (w, h), _hex_to_rgb(bg_parent) + (255,))
        draw = ImageDraw.Draw(img)

        draw.rounded_rectangle((0, 0, w, h), radius=self._radius, fill=bg_color)

        if progress_w >= 4:
            prog_img = Image.new("RGBA", (progress_w, h), (0, 0, 0, 0))
            prog_draw = ImageDraw.Draw(prog_img)
            prog_draw.rounded_rectangle((0, 0, progress_w, h), radius=self._radius, fill=accent_color)

            if self._state == "downloading":
                stripe_img = Image.new("RGBA", (progress_w, h), (0, 0, 0, 0))
                stripe_draw = ImageDraw.Draw(stripe_img)

                accent_rgb = _hex_to_rgb(accent_color)
                stripe_rgb = _blend(accent_rgb, (255, 255, 255), 0.3)
                stripe_color = f"#{stripe_rgb[0]:02x}{stripe_rgb[1]:02x}{stripe_rgb[2]:02x}"

                stripe_w = 12
                offset = (self._tick * 0.8) % (stripe_w * 2)

                for x in range(int(-h - stripe_w * 2), progress_w + stripe_w, stripe_w * 2):
                    sx = x + offset
                    p1 = (sx, 0)
                    p2 = (sx + stripe_w, 0)
                    p3 = (sx + stripe_w - h, h)
                    p4 = (sx - h, h)
                    stripe_draw.polygon([p1, p2, p3, p4], fill=stripe_color)

                prog_img = Image.alpha_composite(prog_img, stripe_img)

            img.paste(prog_img, (0, 0), prog_img)

        self._photo = ImageTk.PhotoImage(img)
        self._canvas.create_image(0, 0, image=self._photo, anchor="nw")

    def destroy(self):
        if self._anim_id:
            try:
                self.after_cancel(self._anim_id)
            except Exception:
                pass
            self._anim_id = None
        super().destroy()


# -- sidebar controls -------------------------------------------------------

class SlideToStar(tk.Frame):
    """Slide-to-action control for starring the repo on GitHub."""

    def __init__(self, master, command=None, width=176, height=40, **kwargs):
        bg_parent = _color(COLORS["sidebar"])

        super().__init__(master, width=width, height=height, bg=bg_parent, bd=0, highlightthickness=0, **kwargs)
        self._command = command
        self._width = width
        self._height = height
        self._unlocked = False
        self._dragging = False
        self._thumb_x = 2
        self._max_x = width - 40 - 2
        self._spring_id = None

        self.pack_propagate(False)
        self.grid_propagate(False)

        self._canvas = tk.Canvas(
            self, width=width, height=height, highlightthickness=0, bd=0, bg=bg_parent
        )
        self._canvas.pack(fill="both", expand=True)

        self._canvas.bind("<ButtonPress-1>", self._on_press)
        self._canvas.bind("<B1-Motion>", self._on_drag)
        self._canvas.bind("<ButtonRelease-1>", self._on_release)

        self._redraw()

    def refresh_theme(self):
        self._redraw()

    def reset(self):
        self._unlocked = False
        self._thumb_x = 2
        self._redraw()

    def _on_press(self, event):
        if self._unlocked:
            return
        if 2 <= event.x <= self._thumb_x + 40:
            self._dragging = True
            self._drag_start_x = event.x - self._thumb_x
            if self._spring_id:
                try:
                    self.after_cancel(self._spring_id)
                except Exception:
                    pass
                self._spring_id = None

    def _on_drag(self, event):
        if not self._dragging:
            return
        new_x = event.x - self._drag_start_x
        self._thumb_x = max(2, min(self._max_x, new_x))
        self._redraw()

    def _on_release(self, event):
        if not self._dragging:
            return
        self._dragging = False

        if self._thumb_x >= self._max_x * 0.85:
            self._thumb_x = self._max_x
            self._unlocked = True
            self._redraw()
            if self._command:
                self._command()
        else:
            self._spring_back()

    def _spring_back(self):
        start_x = self._thumb_x
        steps = 15

        def step(i):
            if self._dragging or self._unlocked:
                return
            t = i / steps
            eased_t = 1.0 - (1.0 - t) ** 3
            self._thumb_x = int(start_x + (2 - start_x) * eased_t)
            self._redraw()
            if i < steps:
                self._spring_id = self.after(16, lambda: step(i + 1))
            else:
                self._spring_id = None

        step(1)

    def _redraw(self):
        self._canvas.delete("all")
        w, h = self._width, self._height
        bg_parent = _color(COLORS["sidebar"])
        self.configure(bg=bg_parent)
        self._canvas.configure(bg=bg_parent)

        if self._unlocked:
            track_fill = "#4CD08A"
            text_color = "#0E0E10"
            text_str = "Starred!"
            opacity = 1.0
        else:
            track_fill = _color(COLORS["github"])
            text_color = _color(COLORS["text_secondary"])
            text_str = "Slide to Star  >"
            # Text fades out as the thumb moves right
            opacity = max(0.0, 1.0 - (self._thumb_x - 2) / (self._max_x * 0.7))

        img = Image.new("RGBA", (w, h), _hex_to_rgb(bg_parent) + (255,))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle((0, 0, w, h), radius=10, fill=track_fill)

        font_file = asset_path("GoldmanUI-Regular.ttf")
        try:
            font = ImageFont.truetype(str(font_file), size=12)
        except Exception:
            font = ImageFont.load_default()

        bbox = draw.textbbox((0, 0), text_str, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        if self._unlocked:
            tx = 4 + (self._thumb_x - 4 - tw) / 2
        else:
            start_x = self._thumb_x + 40
            tx = start_x + (w - 4 - start_x - tw) / 2
        ty = (h - th) / 2 - bbox[1] - 1

        track_rgb = _hex_to_rgb(track_fill)
        text_rgb = _hex_to_rgb(text_color) if isinstance(text_color, str) else text_color
        blended_rgb = _blend(text_rgb, track_rgb, 1.0 - opacity)
        blended_color = f"#{blended_rgb[0]:02x}{blended_rgb[1]:02x}{blended_rgb[2]:02x}"
        draw.text((tx, ty), text_str, font=font, fill=blended_color)

        thumb_fill = _color(COLORS["accent"]) if not self._unlocked else "#0E0E10"
        thumb_icon_color = _color(COLORS["accent_ink"]) if not self._unlocked else "#4CD08A"
        tx1 = self._thumb_x
        ty1 = 2
        tx2 = tx1 + 38
        ty2 = h - 2
        draw.rounded_rectangle((tx1, ty1, tx2, ty2), radius=8, fill=thumb_fill)

        cx = tx1 + 19
        cy = h / 2
        points = []
        for i in range(10):
            angle = -math.pi / 2 + i * math.pi / 5
            radius = 8 if i % 2 == 0 else 3.8
            points.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
        draw.polygon(points, fill=thumb_icon_color)

        self._photo = ImageTk.PhotoImage(img)
        self._canvas.create_image(0, 0, image=self._photo, anchor="nw")

    def destroy(self):
        if self._spring_id:
            try:
                self.after_cancel(self._spring_id)
            except Exception:
                pass
            self._spring_id = None
        super().destroy()


class ThemeToggle(tk.Frame):
    """Sun/moon sliding toggle for theme switching."""

    def __init__(self, master, command=None, **kwargs):
        bg_parent = _color(COLORS["sidebar"])

        super().__init__(master, width=52, height=28, bg=bg_parent, bd=0, highlightthickness=0, **kwargs)
        self._command = command
        self._checked = ctk.get_appearance_mode().lower() == "dark"
        self._thumb_x = 27.0 if self._checked else 3.0
        self._anim_id = None
        self._photo = None

        self.pack_propagate(False)
        self.grid_propagate(False)

        self._canvas = tk.Canvas(
            self, width=52, height=28, highlightthickness=0, bd=0, bg=bg_parent
        )
        self._canvas.pack(fill="both", expand=True)

        self._canvas.bind("<Button-1>", self._toggle)
        self._redraw()

    def refresh_theme(self):
        self._checked = ctk.get_appearance_mode().lower() == "dark"
        self._thumb_x = 27.0 if self._checked else 3.0

        bg_parent = _color(COLORS["sidebar"])
        self.configure(bg=bg_parent)
        self._canvas.configure(bg=bg_parent)
        self._redraw()

    def _toggle(self, _e):
        if self._anim_id:
            try:
                self.after_cancel(self._anim_id)
            except Exception:
                pass
            self._anim_id = None
        self._checked = not self._checked
        self._animate_visual()
        if self._command:
            self.after(1, self._command)

    def _animate_visual(self):
        target_x = 27.0 if self._checked else 3.0
        start_x = self._thumb_x
        steps = 10

        def step(i):
            t = i / steps
            eased_t = 1.0 - (1.0 - t) ** 3
            self._thumb_x = start_x + (target_x - start_x) * eased_t
            self._redraw()
            if i < steps:
                self._anim_id = self.after(16, lambda: step(i + 1))
            else:
                self._anim_id = None

        step(1)

    def _redraw(self):
        self._canvas.delete("all")
        w, h = 52, 28
        bg_parent = _color(COLORS["sidebar"])
        self._canvas.configure(bg=bg_parent)

        if self._checked:
            track_color = "#0F191E"
            thumb_color = "#E2F1F2"
            icon_color = "#0F191E"
        else:
            track_color = "#a5cce8"
            thumb_color = "#f5d76e"
            icon_color = "#9a6b00"

        img = Image.new("RGBA", (w, h), _hex_to_rgb(bg_parent) + (255,))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle((0, 0, w, h), radius=14, fill=track_color)

        tx = self._thumb_x
        draw.ellipse((tx, 3, tx + 22, 25), fill=thumb_color)
        cx = tx + 11
        cy = 14
        if self._checked:
            # Crescent moon
            draw.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), fill=icon_color)
            draw.ellipse((cx - 2, cy - 7, cx + 8, cy + 5), fill=thumb_color)
        else:
            # Sun with rays
            draw.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), outline=icon_color, width=2)
            for x1, y1, x2, y2 in (
                (cx, cy - 9, cx, cy - 7),
                (cx, cy + 7, cx, cy + 9),
                (cx - 9, cy, cx - 7, cy),
                (cx + 7, cy, cx + 9, cy),
            ):
                draw.line((x1, y1, x2, y2), fill=icon_color, width=1)

        self._photo = ImageTk.PhotoImage(img)
        self._canvas.create_image(0, 0, image=self._photo, anchor="nw")

    def destroy(self):
        if self._anim_id:
            try:
                self.after_cancel(self._anim_id)
            except Exception:
                pass
            self._anim_id = None
        super().destroy()


class ShimmerText(ctk.CTkFrame):
    """Brand text on the sidebar; static render, no idle animation loop."""

    def __init__(self, master, text, font_size=20, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self._text = text
        self._font = (BRAND_FONT_FAMILY, font_size, "bold")
        self._font_obj = tkfont.Font(family=BRAND_FONT_FAMILY, size=font_size, weight="bold")
        self._canvas = tk.Canvas(
            self,
            width=max(100, self._font_obj.measure(text) + 10),
            height=font_size + 16,
            highlightthickness=0,
            bd=0,
        )
        self._canvas.pack(fill="both", expand=True)
        self.refresh_theme()

    def refresh_theme(self):
        self._canvas.delete("all")
        mode_idx = _mode_idx()
        bg = COLORS["sidebar"][mode_idx]
        self._canvas.configure(bg=bg)
        text_color = "#fffbef" if mode_idx == 0 else COLORS["text"][mode_idx]
        self._canvas.create_text(2, 4, text=self._text, fill=text_color, font=self._font, anchor="nw")


# -- loaders ----------------------------------------------------------------

class GyroLoader(ctk.CTkFrame):
    """Orbiting-dots loading spinner. Only animates while started."""

    def __init__(self, master, size=34, **kwargs):
        super().__init__(master, width=size, height=size, fg_color="transparent", **kwargs)
        self._size = size
        self._tick = 0
        self._after_id = None
        self._running = False
        self._canvas = tk.Canvas(self, width=size, height=size, highlightthickness=0, bd=0)
        self._canvas.pack(fill="both", expand=True)

    def start(self):
        if not self._running:
            self._running = True
            self._animate()

    def stop(self):
        self._running = False
        if self._after_id:
            try:
                self.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None

    def _animate(self):
        if not self._running:
            return
        self._canvas.delete("all")
        bg = _color(COLORS["surface"])
        self._canvas.configure(bg=bg)

        s = self._size
        cx = s / 2
        cy = s / 2

        track_color = _color(COLORS["border"])
        accent_color = _color(COLORS["accent"])
        planet1_color = _color(COLORS["accent"])

        A1 = s / 2 - 3
        B1 = A1 * 0.4
        phi1 = 0.523
        cos_phi1 = math.cos(phi1)
        sin_phi1 = math.sin(phi1)
        theta1 = self._tick * 0.08

        A2 = A1 * 0.65
        B2 = A2 * 0.4
        phi2 = -0.523
        cos_phi2 = math.cos(phi2)
        sin_phi2 = math.sin(phi2)
        theta2 = -self._tick * 0.12

        core_r = 3.5
        self._canvas.create_oval(
            cx - core_r, cy - core_r, cx + core_r, cy + core_r,
            fill=accent_color, outline=""
        )

        points1 = []
        for i in range(16):
            ang = i * (2 * math.pi / 16)
            dx = A1 * math.cos(ang)
            dy = B1 * math.sin(ang)
            rx = dx * cos_phi1 - dy * sin_phi1
            ry = dx * sin_phi1 + dy * cos_phi1
            points1.append((cx + rx, cy + ry))

        for i in range(16):
            p1 = points1[i]
            p2 = points1[(i + 1) % 16]
            self._canvas.create_line(p1[0], p1[1], p2[0], p2[1], fill=track_color, width=1)

        points2 = []
        for i in range(12):
            ang = i * (2 * math.pi / 12)
            dx = A2 * math.cos(ang)
            dy = B2 * math.sin(ang)
            rx = dx * cos_phi2 - dy * sin_phi2
            ry = dx * sin_phi2 + dy * cos_phi2
            points2.append((cx + rx, cy + ry))

        for i in range(12):
            p1 = points2[i]
            p2 = points2[(i + 1) % 12]
            self._canvas.create_line(p1[0], p1[1], p2[0], p2[1], fill=track_color, width=1)

        dx1 = A1 * math.cos(theta1)
        dy1 = B1 * math.sin(theta1)
        rx1 = dx1 * cos_phi1 - dy1 * sin_phi1
        ry1 = dx1 * sin_phi1 + dy1 * cos_phi1
        px1, py1 = cx + rx1, cy + ry1
        pr1 = 3.0
        self._canvas.create_oval(
            px1 - pr1, py1 - pr1, px1 + pr1, py1 + pr1,
            fill=planet1_color, outline=""
        )

        dx2 = A2 * math.cos(theta2)
        dy2 = B2 * math.sin(theta2)
        rx2 = dx2 * cos_phi2 - dy2 * sin_phi2
        ry2 = dx2 * sin_phi2 + dy2 * cos_phi2
        px2, py2 = cx + rx2, cy + ry2
        pr2 = 2.2
        self._canvas.create_oval(
            px2 - pr2, py2 - pr2, px2 + pr2, py2 + pr2,
            fill=accent_color, outline=""
        )

        self._tick += 1
        self._after_id = self.after(16, self._animate)

    def destroy(self):
        self.stop()
        super().destroy()


# -- dropdown ---------------------------------------------------------------

class AnimatedDropdown(ctk.CTkFrame):
    """Custom floating dropdown with no layout shift."""

    def __init__(self, master, values, command=None, width=160, height=36, bg_key="surface", **kwargs):
        super().__init__(master, width=width, height=height, fg_color="transparent", **kwargs)
        self._values = values
        self._command = command
        self._width = width
        self._height = height
        self._bg_key = bg_key
        self._selected = values[0] if values else ""
        self._open = False
        self._popup = None
        self._outside_bind = None
        self._configure_bind = None
        self.pack_propagate(False)
        self.grid_propagate(False)

        self._header = ctk.CTkFrame(
            self,
            width=width,
            height=height,
            corner_radius=RADIUS_BUTTON,
        )
        self._header.pack(fill="x")
        self._header.pack_propagate(False)
        self._label = ctk.CTkLabel(
            self._header,
            text=self._selected,
            font=(FONT_FAMILY, 13, "bold"),
            anchor="w",
        )
        self._label.pack(side="left", fill="both", expand=True, padx=(12, 4))
        self._chevron = tk.Canvas(
            self._header,
            width=28,
            height=height,
            bd=0,
            highlightthickness=0,
        )
        self._chevron.pack(side="right", padx=(0, 4))
        for widget in (self, self._header, self._label, self._chevron):
            widget.bind("<Button-1>", self._toggle, add="+")
            widget.bind("<Enter>", lambda _e: self._set_header_hover(True), add="+")
            widget.bind("<Leave>", lambda _e: self._set_header_hover(False), add="+")
        self.refresh_theme()

    def get(self):
        return self._selected

    def set(self, value):
        self._selected = value
        self._label.configure(text=value)

    def refresh_theme(self):
        bg = _color(COLORS.get(self._bg_key, COLORS["surface"]))
        self.configure(fg_color="transparent", bg_color=bg)
        self._header.configure(
            fg_color=_color(COLORS["input_bg"]),
            border_color=_color(COLORS["border"]),
            border_width=1,
        )
        self._label.configure(text=self._selected, text_color=_color(COLORS["text"]))
        self._draw_chevron()
        if self._popup is not None and self._popup.winfo_exists():
            self._style_popup()

    def _set_header_hover(self, active):
        if self._open:
            return
        self._header.configure(
            fg_color=_color(COLORS["surface_hover"] if active else COLORS["input_bg"])
        )

    def _draw_chevron(self):
        self._chevron.delete("all")
        bg = _color(COLORS["input_bg"])
        self._chevron.configure(bg=bg)
        color = _color(COLORS["text_secondary"])
        if self._open:
            points = ((8, 18), (14, 12), (20, 18))
        else:
            points = ((8, 14), (14, 20), (20, 14))
        self._chevron.create_line(*points[0], *points[1], fill=color, width=2, capstyle="round")
        self._chevron.create_line(*points[1], *points[2], fill=color, width=2, capstyle="round")

    def _toggle(self, _event=None):
        if self._open:
            self._close()
        else:
            self._open_popup()

    def _select(self, value):
        self._selected = value
        self._label.configure(text=value)
        self._close()
        if self._command:
            self._command(value)

    def _open_popup(self):
        if self._popup is not None and self._popup.winfo_exists():
            self._popup.destroy()
        self._open = True
        self._draw_chevron()
        top = self.winfo_toplevel()
        self.update_idletasks()
        x = self.winfo_rootx()
        y = self.winfo_rooty() + self._height + 6
        popup_h = len(self._values) * 34 + 10
        self._popup = ctk.CTkToplevel(top)
        self._popup.overrideredirect(True)
        self._popup.transient(top)
        self._popup.geometry(f"{self._width}x{popup_h}+{x}+{y}")
        self._popup.attributes("-topmost", True)
        self._popup.configure(fg_color=_color(COLORS["surface"]))
        self._style_popup()
        self._popup.lift()
        self._outside_bind = top.bind("<Button-1>", self._maybe_close_from_root, add="+")
        # Close if the window itself moves or resizes (bindings on a toplevel
        # also fire for children, so filter to the toplevel widget).
        self._configure_bind = top.bind(
            "<Configure>",
            lambda e, t=top: self._close() if e.widget is t else None,
            add="+",
        )

    def _style_popup(self):
        if self._popup is None or not self._popup.winfo_exists():
            return
        for child in self._popup.winfo_children():
            child.destroy()
        shell = ctk.CTkFrame(
            self._popup,
            fg_color=_color(COLORS["surface"]),
            corner_radius=RADIUS_BUTTON,
            border_width=1,
            border_color=_color(COLORS["border"]),
        )
        shell.pack(fill="both", expand=True)
        for value in self._values:
            selected = value == self._selected
            btn = ctk.CTkButton(
                shell,
                text=value,
                height=30,
                anchor="w",
                command=lambda v=value: self._select(v),
                font=(FONT_FAMILY, 12, "bold"),
                fg_color=_color(COLORS["surface_hover"]) if selected else "transparent",
                hover_color=_color(COLORS["surface_hover"]),
                text_color=_color(COLORS["text"]),
                corner_radius=6,
                border_width=0,
            )
            btn.pack(fill="x", padx=4, pady=(4 if value == self._values[0] else 1, 1))

    def _maybe_close_from_root(self, event):
        if not self._open:
            return
        x1 = self.winfo_rootx()
        y1 = self.winfo_rooty()
        x2 = x1 + self._width
        y2 = y1 + self._height
        px1 = self._popup.winfo_rootx() if self._popup is not None and self._popup.winfo_exists() else 0
        py1 = self._popup.winfo_rooty() if self._popup is not None and self._popup.winfo_exists() else 0
        px2 = px1 + self._width
        py2 = py1 + (len(self._values) * 34 + 10)
        inside_header = x1 <= event.x_root <= x2 and y1 <= event.y_root <= y2
        inside_popup = px1 <= event.x_root <= px2 and py1 <= event.y_root <= py2
        if not inside_header and not inside_popup:
            self._close()

    def _close(self):
        if not self._open and self._popup is None:
            return
        self._open = False
        self._draw_chevron()
        if self._popup is not None and self._popup.winfo_exists():
            self._popup.destroy()
        self._popup = None
        top = self.winfo_toplevel()
        if self._outside_bind:
            try:
                top.unbind("<Button-1>", self._outside_bind)
            except Exception:
                pass
            self._outside_bind = None
        if self._configure_bind:
            try:
                top.unbind("<Configure>", self._configure_bind)
            except Exception:
                pass
            self._configure_bind = None

    def destroy(self):
        self._close()
        super().destroy()
