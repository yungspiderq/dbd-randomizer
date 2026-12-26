"""Stable Qt appearance settings and palettes, independent of PySide6.

Appearance is stored inside the existing config's options map. Old installs
get the default Bloodweb (crimson) theme at 100% scale without migration or loss of data.
"""
from __future__ import annotations

import math

SCALES = (0.90, 1.00, 1.10, 1.20)
DEFAULT_THEME = "crimson"
THEMES = {
    # Entity / Bloodweb Premium palettes: deep obsidian ground, crisp high-contrast ink,
    # and vivid DBD-inspired accent glows.
    "crimson": {
        "title": "BLOODWEB", "description": "Обсидиан и алая Кровавая паутина",
        "background": "#08090c", "sidebar": "#0d0f14", "surface": "#13161e",
        "surfaceHi": "#1d2230", "panel": "#171b25", "button": "#1e2432",
        "buttonHover": "#283042", "stroke": "#2c3242", "muted": "#a3acb9",
        "text": "#f5f6fa", "accent": "#e63946", "accentHover": "#ff4d5a",
        "accentSoft": "#ff8fa3", "glow": "#e63946", "input": "#131722",
        "inputStroke": "#353d50", "inputFocus": "#e63946", "navActive": "#25161c",
        "navHover": "#181a24", "chart": "#e63946", "chartAlt": "#f4a261",
    },
    "frost": {
        "title": "FROST", "description": "Ледяной туман и крио-сталь",
        "background": "#070b10", "sidebar": "#0c1119", "surface": "#111824",
        "surfaceHi": "#1b2638", "panel": "#161f2e", "button": "#1d293b",
        "buttonHover": "#26364d", "stroke": "#2b3c54", "muted": "#9db4cc",
        "text": "#f2f7fc", "accent": "#38bdf8", "accentHover": "#5cd0ff",
        "accentSoft": "#93ddff", "glow": "#38bdf8", "input": "#111a27",
        "inputStroke": "#334863", "inputFocus": "#38bdf8", "navActive": "#132638",
        "navHover": "#141e2c", "chart": "#38bdf8", "chartAlt": "#818cf8",
    },
    "violet": {
        "title": "ENTITY VOID", "description": "Бездна Сущности и ультрафиолет",
        "background": "#0a0810", "sidebar": "#100d19", "surface": "#161223",
        "surfaceHi": "#231c36", "panel": "#1c172c", "button": "#251f38",
        "buttonHover": "#31294a", "stroke": "#372e52", "muted": "#afa7c7",
        "text": "#f5f2fc", "accent": "#a855f7", "accentHover": "#c084fc",
        "accentSoft": "#d8b4fe", "glow": "#a855f7", "input": "#171226",
        "inputStroke": "#443866", "inputFocus": "#a855f7", "navActive": "#261b3d",
        "navHover": "#1b152b", "chart": "#a855f7", "chartAlt": "#f472b6",
    },
    "iridescent": {
        "title": "IRIDESCENT", "description": "Ультра-редкий радужный блеск",
        "background": "#09080d", "sidebar": "#100e16", "surface": "#17131f",
        "surfaceHi": "#251d33", "panel": "#1d1827", "button": "#282135",
        "buttonHover": "#362c47", "stroke": "#423352", "muted": "#b8aac4",
        "text": "#faf5fb", "accent": "#ec4899", "accentHover": "#f472b6",
        "accentSoft": "#f9a8d4", "glow": "#ec4899", "input": "#171222",
        "inputStroke": "#4e3b63", "inputFocus": "#ec4899", "navActive": "#2d192c",
        "navHover": "#1e1627", "chart": "#ec4899", "chartAlt": "#f59e0b",
    },
    "auric": {
        "title": "AURIC GOLD", "description": "Золото Ауры и тёмный обсидиан",
        "background": "#0a0907", "sidebar": "#12100c", "surface": "#191611",
        "surfaceHi": "#282219", "panel": "#201c16", "button": "#2b251d",
        "buttonHover": "#383026", "stroke": "#453b2d", "muted": "#bfb5a3",
        "text": "#faf7f0", "accent": "#f59e0b", "accentHover": "#fbbf24",
        "accentSoft": "#fde68a", "glow": "#f59e0b", "input": "#191510",
        "inputStroke": "#524634", "inputFocus": "#f59e0b", "navActive": "#2e2414",
        "navHover": "#1f1b14", "chart": "#f59e0b", "chartAlt": "#ef4444",
    },
}


def normalize(options=None):
    options = options if isinstance(options, dict) else {}
    theme = options.get("qt_theme", DEFAULT_THEME)
    if not isinstance(theme, str) or theme not in THEMES:
        theme = DEFAULT_THEME
    raw_scale = options.get("qt_scale", 1.0)
    if type(raw_scale) not in (float, int) or not math.isfinite(raw_scale):
        scale = 1.0
    else:
        scale = min(SCALES, key=lambda value: abs(raw_scale - value))
    animations = options.get("qt_animations", True)
    if type(animations) is not bool:
        animations = True
    return {"theme": theme, "scale": scale, "animations": animations}


def palette(theme):
    return dict(THEMES.get(theme, THEMES[DEFAULT_THEME]))


def write_to_options(options, state):
    options["qt_theme"] = state["theme"]
    options["qt_scale"] = state["scale"]
    options["qt_animations"] = state["animations"]
