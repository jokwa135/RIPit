import ctypes

from core.paths import asset_path


def _load_font():
    path = asset_path("GoldmanUI-Regular.ttf")
    if path.exists():
        try:
            ctypes.windll.gdi32.AddFontResourceExW(str(path), 0x10, 0)
        except Exception:
            pass


_load_font()

# ---------------------------------------------------------------------------
# Themeable palette
#
# The user picks an ACCENT (the one hue that drives buttons, spinner, progress,
# active states) and a BACKDROP (the neutral shell). Each is defined for light
# and dark. COLORS is assembled from the two selections; success/error stay
# fixed semantic colors regardless of accent.
#
# COLORS values are LISTS [light, dark] (not tuples) on purpose: CustomTkinter
# stores the reference and re-reads it on every redraw, so mutating the list
# contents in place lets a live theme change repaint the whole app.
# ---------------------------------------------------------------------------

# key -> display name (order defines the picker order)
ACCENT_NAMES = {
    "cyan": "Electric Cyan",
    "green": "Signal Green",
    "amber": "Molten Amber",
    "indigo": "Iris Indigo",
    "magenta": "Hot Magenta",
}
BACKDROP_NAMES = {
    "plum_ink": "Plum Ink",
    "graphite": "Graphite",
    "true_black": "True Black",
    "warm_charcoal": "Warm Charcoal",
    "slate": "Slate",
}

DEFAULT_ACCENT = "cyan"
DEFAULT_BACKDROP = "graphite"

# Each accent: mode -> (base, hover, pressed, ink, grad=(c1, c2, c3))
_ACCENTS = {
    "cyan": {
        "dark":  ("#4CC2FF", "#6BD0FF", "#2FA9E8", "#062231", ("#5CCBFF", "#2A9FE0", "#5CCBFF")),
        "light": ("#1F88C9", "#2E9AD8", "#1876B0", "#FFFFFF", ("#3AA3E0", "#1F88C9", "#3AA3E0")),
    },
    "green": {
        "dark":  ("#22C55E", "#3AD673", "#17A552", "#04231A", ("#2ED06A", "#17A552", "#2ED06A")),
        "light": ("#16A34A", "#22B85A", "#128040", "#FFFFFF", ("#22C55E", "#16A34A", "#22C55E")),
    },
    "amber": {
        "dark":  ("#FF9A3C", "#FFB05C", "#F5811A", "#2A1600", ("#FFA24C", "#F5811A", "#FFA24C")),
        "light": ("#E07E1E", "#F08E2C", "#C56A12", "#FFFFFF", ("#F59A3C", "#E07E1E", "#F59A3C")),
    },
    "indigo": {
        "dark":  ("#5E6AD2", "#7480E6", "#4B57BE", "#FFFFFF", ("#6E79E6", "#5361C8", "#6E79E6")),
        "light": ("#5460CC", "#5864CE", "#4350B4", "#FFFFFF", ("#6470E0", "#4E5AC4", "#6470E0")),
    },
    "magenta": {
        "dark":  ("#FF4D8D", "#FF6BA0", "#D83C74", "#FFFFFF", ("#FF6FA8", "#E23D82", "#FF6FA8")),
        "light": ("#E23D82", "#F04E92", "#C2306E", "#FFFFFF", ("#F45C9C", "#D8367A", "#F45C9C")),
    },
}

# Each backdrop: mode -> dict of neutral roles
_BACKDROPS = {
    "plum_ink": {
        "dark":  dict(bg="#17111D", surface="#1F1728", surface_hover="#281D33", border="#3A2B48",
                      input_bg="#140F1A", sidebar="#110B17", text="#EEF1F4", text_secondary="#9A90A4"),
        "light": dict(bg="#F6F1F6", surface="#FFFFFF", surface_hover="#F2EAF1", border="#E6DBE8",
                      input_bg="#FBF7FB", sidebar="#EFE6EF", text="#1A141D", text_secondary="#6B6070"),
    },
    "graphite": {
        "dark":  dict(bg="#12151A", surface="#191D24", surface_hover="#20262E", border="#2B323B",
                      input_bg="#10141A", sidebar="#0D1015", text="#EEF1F4", text_secondary="#A6AFBA"),
        "light": dict(bg="#EEF1F4", surface="#FFFFFF", surface_hover="#E7ECF1", border="#DCE3EA",
                      input_bg="#F5F8FB", sidebar="#E7EBF0", text="#141A20", text_secondary="#5C6670"),
    },
    "true_black": {
        "dark":  dict(bg="#08080B", surface="#131318", surface_hover="#1B1B22", border="#27272F",
                      input_bg="#0D0D12", sidebar="#050508", text="#F0F1F4", text_secondary="#8A8A93"),
        "light": dict(bg="#F4F4F6", surface="#FFFFFF", surface_hover="#ECECF0", border="#DCDCE2",
                      input_bg="#F8F8FA", sidebar="#EAEAEF", text="#121216", text_secondary="#5A5A63"),
    },
    "warm_charcoal": {
        "dark":  dict(bg="#17141A", surface="#1F1B24", surface_hover="#26212C", border="#342B3A",
                      input_bg="#141117", sidebar="#100D13", text="#F2EEF4", text_secondary="#9B9098"),
        "light": dict(bg="#F5F2F4", surface="#FFFFFF", surface_hover="#EFEAEE", border="#E2DAE0",
                      input_bg="#FAF7F9", sidebar="#EEE7EC", text="#1A141A", text_secondary="#6B6068"),
    },
    "slate": {
        "dark":  dict(bg="#0F1420", surface="#171D2B", surface_hover="#1F2637", border="#2C3446",
                      input_bg="#0C1018", sidebar="#0A0E18", text="#EEF2F8", text_secondary="#8892A2"),
        "light": dict(bg="#EEF1F6", surface="#FFFFFF", surface_hover="#E6EBF3", border="#D6DDE9",
                      input_bg="#F4F7FB", sidebar="#E6EBF3", text="#131A26", text_secondary="#58627A"),
    },
}

# Fixed semantic colors (independent of accent so "done" always reads as done)
_SUCCESS = ("#12A06A", "#37D39A")   # (light, dark)
_ERROR = ("#C23A54", "#FF6B7D")
# Toasts are a neutral inverse chip, constant across backdrops.
_TOAST = ("#15161A", "#F3F4F6")
_TOAST_TEXT = ("#F3F4F6", "#15161A")

_state = {"accent": DEFAULT_ACCENT, "backdrop": DEFAULT_BACKDROP}

# Assembled live palette (lists so CustomTkinter re-reads them on redraw).
COLORS = {}
GRADIENT_LIGHT = ["#F45C9C", "#D8367A", "#F45C9C"]
GRADIENT_DARK = ["#FF6FA8", "#E23D82", "#FF6FA8"]

# Legacy names still imported elsewhere.
PUSH_TEXT = "#0E0E10"
PUSH_BG = "#FF4D8D"
PUSH_SHADOW = "#B36200"


def _set(key, light, dark):
    slot = COLORS.get(key)
    if isinstance(slot, list):
        slot[0], slot[1] = light, dark
    else:
        COLORS[key] = [light, dark]


def _luminance(hex_color):
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels]
    return sum(v * w for v, w in zip(linear, (0.2126, 0.7152, 0.0722)))


def _contrast(ink, background):
    a, b = _luminance(ink), _luminance(background)
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


def _button_palette(accent):
    """Keep the base hue; make every interactive state readable with one ink.

    Some retained palettes straddle the black/white crossover (notably Indigo).
    Picking the best worst-case ink alone cannot satisfy WCAG for those pairs.
    Adjust only failing surfaces toward the opposite pole, with rounding margin.
    """
    ink = max(("#000000", "#FFFFFF"), key=lambda value: _contrast(value, accent[0]))
    target = 255 if ink == "#000000" else 0
    surfaces = []
    for background in accent[:3]:
        channels = [int(background[i:i + 2], 16) for i in (1, 3, 5)]
        for step in range(101):
            adjusted = "#" + "".join(f"{round(c + (target - c) * step / 100):02X}" for c in channels)
            if _contrast(ink, adjusted) >= 4.6:
                surfaces.append(adjusted)
                break
    return (*surfaces, ink)


def _rebuild():
    acc = _ACCENTS[_state["accent"]]
    bd = _BACKDROPS[_state["backdrop"]]
    al, ad = _button_palette(acc["light"]), _button_palette(acc["dark"])
    bl, bd_ = bd["light"], bd["dark"]

    for role in ("bg", "surface", "surface_hover", "border", "input_bg",
                 "sidebar", "text", "text_secondary"):
        _set(role, bl[role], bd_[role])

    _set("accent", al[0], ad[0])
    _set("accent_hover", al[1], ad[1])
    _set("accent_pressed", al[2], ad[2])
    _set("accent_text", al[3], ad[3])
    _set("accent_ink", al[3], ad[3])
    _set("focus", "#141A20", "#EEF1F4")
    # Nav highlight / active states follow the accent.
    _set("sidebar_active", al[0], ad[0])
    _set("sidebar_text", bl["text"], bd_["text"])
    _set("sidebar_text_secondary", bl["text_secondary"], bd_["text_secondary"])

    _set("success", _SUCCESS[0], _SUCCESS[1])
    _set("error", _ERROR[0], _ERROR[1])
    _set("toast", _TOAST[0], _TOAST[1])
    _set("toast_text", _TOAST_TEXT[0], _TOAST_TEXT[1])

    # The Star button reuses neutral surfaces.
    _set("github", bl["surface"], bd_["surface"])
    _set("github_hover", bl["surface_hover"], bd_["surface_hover"])
    _set("github_text", bl["text"], bd_["text"])
    _set("github_border", bl["border"], bd_["border"])

    GRADIENT_LIGHT[:] = list(acc["light"][4])
    GRADIENT_DARK[:] = list(acc["dark"][4])

    global PUSH_BG
    PUSH_BG = ad[0]


def set_accent(key):
    if key in _ACCENTS:
        _state["accent"] = key
        _rebuild()


def set_backdrop(key):
    if key in _BACKDROPS:
        _state["backdrop"] = key
        _rebuild()


def apply(accent=None, backdrop=None):
    if accent in _ACCENTS:
        _state["accent"] = accent
    if backdrop in _BACKDROPS:
        _state["backdrop"] = backdrop
    _rebuild()


def current_accent():
    return _state["accent"]


def current_backdrop():
    return _state["backdrop"]


def current_gradient(mode):
    return list(GRADIENT_DARK) if str(mode).lower() == "dark" else list(GRADIENT_LIGHT)


_rebuild()

# Tahoma is intentional: a Windows Segoe UI substitution can resolve to a
# decorative font while Tk's font actual still claims the requested family.
FONT_FAMILY = "Tahoma"
BRAND_FONT_FAMILY = "GoldmanUI"
RADIUS_CARD = 10
RADIUS_BUTTON = 8
RADIUS_INPUT = 8
