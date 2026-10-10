import customtkinter as ctk
import random
from PIL import Image

from core.paths import asset_path
from ui.theme import COLORS, FONT_FAMILY


class SplashScreen(ctk.CTkToplevel):
    def __init__(self, master, duration_ms=1250):
        super().__init__(master)
        self.duration_ms = duration_ms
        self.overrideredirect(True)
        self.configure(fg_color=COLORS["bg"])
        self.attributes("-topmost", True)

        width, height = 420, 260
        x = int((self.winfo_screenwidth() - width) / 2)
        y = int((self.winfo_screenheight() - height) / 2)
        self.geometry(f"{width}x{height}+{x}+{y}")

        shell = ctk.CTkFrame(self, fg_color=COLORS["surface"], corner_radius=26, border_width=1, border_color=COLORS["border"])
        shell.pack(fill="both", expand=True, padx=18, pady=18)

        self._icon = None
        icon_path = asset_path("getrip-icon-polished-transparent.png")
        if icon_path.exists():
            img = Image.open(icon_path)
            self._icon = ctk.CTkImage(light_image=img, dark_image=img, size=(82, 82))
            ctk.CTkLabel(shell, text="", image=self._icon).pack(pady=(28, 10))

        self._title = ctk.CTkLabel(shell, text="GetRip", font=(FONT_FAMILY, 26, "bold"), text_color=COLORS["text"])
        self._title.pack()
        ctk.CTkLabel(shell, text="by J.S.", font=(FONT_FAMILY, 13), text_color=COLORS["text_secondary"]).pack(pady=(4, 18))

        self._bar = ctk.CTkProgressBar(shell, width=220, height=5, corner_radius=4, progress_color=COLORS["accent"], fg_color=COLORS["border"])
        self._bar.pack()
        self._bar.set(0)
        self._tick = 0
        self._scramble_tick = 0
        self._after_id = None
        self._scramble_id = None
        self._animate()
        self._scramble()

    def _scramble(self):
        target = "GetRip"
        glyphs = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
        locked = min(len(target), self._scramble_tick // 3)
        text = target[:locked] + "".join(random.choice(glyphs) for _ in target[locked:])
        self._title.configure(text=text)
        self._scramble_tick += 1
        if locked < len(target):
            self._scramble_id = self.after(55, self._scramble)
        else:
            self._title.configure(text=target)

    def _animate(self):
        self._tick += 1
        value = min(1.0, self._tick / 20)
        self._bar.set(value)
        if value < 1.0:
            self._after_id = self.after(max(20, int(self.duration_ms / 20)), self._animate)

    def destroy(self):
        if self._after_id:
            try:
                self.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None
        if self._scramble_id:
            try:
                self.after_cancel(self._scramble_id)
            except Exception:
                pass
            self._scramble_id = None
        super().destroy()
