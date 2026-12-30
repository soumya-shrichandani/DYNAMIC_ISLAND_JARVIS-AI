"""
JARVIS - Cyber-Holographic Theme Engine & Style System
Glassmorphism, neon luminescence, and dynamic palette presets.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# =========================================================================================
"""

from __future__ import annotations

import re
from typing import Dict
from PyQt6.QtGui import QColor


THEMES: Dict[str, Dict[str, str]] = {
    "arc_cyan": {
        "name": "Cyber Arc Cyan",
        "primary": "#00f3ff",
        "primary_dim": "rgba(0, 243, 255, 0.15)",
        "primary_glow": "rgba(0, 243, 255, 0.35)",
        "secondary": "#0077b6",
        "bg_dark": "#03080e",
        "bg_glass": "rgba(5, 16, 28, 0.82)",
        "bg_card": "rgba(8, 24, 42, 0.70)",
        "border": "#00a8cc",
        "border_glow": "rgba(0, 243, 255, 0.45)",
        "text_main": "#e0f7fa",
        "text_dim": "#709aa8",
        "accent": "#00f3ff",
        "success": "#00ff88",
        "warning": "#ffb700",
        "danger": "#ff0055"
    },
    "cyber_gold": {
        "name": "Apex Titanium Gold",
        "primary": "#ffb700",
        "primary_dim": "rgba(255, 183, 0, 0.15)",
        "primary_glow": "rgba(255, 183, 0, 0.35)",
        "secondary": "#cc8800",
        "bg_dark": "#0c0802",
        "bg_glass": "rgba(22, 16, 5, 0.82)",
        "bg_card": "rgba(35, 25, 8, 0.70)",
        "border": "#cc8800",
        "border_glow": "rgba(255, 183, 0, 0.45)",
        "text_main": "#fff8e7",
        "text_dim": "#aa9568",
        "accent": "#ffb700",
        "success": "#00ff88",
        "warning": "#ff8800",
        "danger": "#ff2244"
    },
    "neon_crimson": {
        "name": "Neon Crimson",
        "primary": "#ff0044",
        "primary_dim": "rgba(255, 0, 68, 0.15)",
        "primary_glow": "rgba(255, 0, 68, 0.35)",
        "secondary": "#aa0022",
        "bg_dark": "#0e0205",
        "bg_glass": "rgba(26, 4, 10, 0.82)",
        "bg_card": "rgba(40, 8, 16, 0.70)",
        "border": "#aa0033",
        "border_glow": "rgba(255, 0, 68, 0.45)",
        "text_main": "#ffe8ed",
        "text_dim": "#b56c7e",
        "accent": "#ff0044",
        "success": "#00ff88",
        "warning": "#ffb700",
        "danger": "#ff0044"
    },
    "deep_violet": {
        "name": "Quantum Realm Violet",
        "primary": "#bd00ff",
        "primary_dim": "rgba(189, 0, 255, 0.15)",
        "primary_glow": "rgba(189, 0, 255, 0.35)",
        "secondary": "#7700aa",
        "bg_dark": "#0a0212",
        "bg_glass": "rgba(18, 4, 32, 0.82)",
        "bg_card": "rgba(30, 8, 50, 0.70)",
        "border": "#8800cc",
        "border_glow": "rgba(189, 0, 255, 0.45)",
        "text_main": "#fae8ff",
        "text_dim": "#a274b8",
        "accent": "#bd00ff",
        "success": "#00ff88",
        "warning": "#ffb700",
        "danger": "#ff0055"
    },
    "matrix_emerald": {
        "name": "Cyber Matrix Emerald",
        "primary": "#00ff66",
        "primary_dim": "rgba(0, 255, 102, 0.15)",
        "primary_glow": "rgba(0, 255, 102, 0.35)",
        "secondary": "#009933",
        "bg_dark": "#020e06",
        "bg_glass": "rgba(4, 25, 12, 0.82)",
        "bg_card": "rgba(8, 40, 20, 0.70)",
        "border": "#00aa44",
        "border_glow": "rgba(0, 255, 102, 0.45)",
        "text_main": "#e8ffef",
        "text_dim": "#70b885",
        "accent": "#00ff66",
        "success": "#00ff66",
        "warning": "#ffb700",
        "danger": "#ff0055"
    },
    "apple_obsidian": {
        "name": "Pure Obsidian Glass",
        "primary": "#e2f1f8",
        "primary_dim": "rgba(226, 241, 248, 0.14)",
        "primary_glow": "rgba(226, 241, 248, 0.28)",
        "secondary": "#6c7a89",
        "bg_dark": "#030406",
        "bg_glass": "rgba(6, 8, 12, 0.86)",
        "bg_card": "rgba(18, 22, 28, 0.76)",
        "border": "#3b4856",
        "border_glow": "rgba(226, 241, 248, 0.35)",
        "text_main": "#f5f9fc",
        "text_dim": "#90a4ae",
        "accent": "#e2f1f8",
        "success": "#30d158",
        "warning": "#ffd60a",
        "danger": "#ff453a"
    },
    "frost_silver": {
        "name": "Frost Titanium Silver",
        "primary": "#b8d4ff",
        "primary_dim": "rgba(184, 212, 255, 0.16)",
        "primary_glow": "rgba(184, 212, 255, 0.34)",
        "secondary": "#5c769e",
        "bg_dark": "#0a1019",
        "bg_glass": "rgba(18, 26, 38, 0.82)",
        "bg_card": "rgba(28, 38, 54, 0.72)",
        "border": "#6f8db8",
        "border_glow": "rgba(184, 212, 255, 0.42)",
        "text_main": "#eef4ff",
        "text_dim": "#8da2c2",
        "accent": "#b8d4ff",
        "success": "#32d74b",
        "warning": "#ffb700",
        "danger": "#ff453a"
    },
    "ocean_cobalt": {
        "name": "Deep Ocean Cobalt",
        "primary": "#3b9eff",
        "primary_dim": "rgba(59, 158, 255, 0.16)",
        "primary_glow": "rgba(59, 158, 255, 0.35)",
        "secondary": "#0059b3",
        "bg_dark": "#020a18",
        "bg_glass": "rgba(5, 18, 38, 0.84)",
        "bg_card": "rgba(9, 28, 56, 0.72)",
        "border": "#2277d4",
        "border_glow": "rgba(59, 158, 255, 0.45)",
        "text_main": "#e6f2ff",
        "text_dim": "#6ea0d4",
        "accent": "#3b9eff",
        "success": "#00ff88",
        "warning": "#ffb700",
        "danger": "#ff3b5c"
    },
    "sunset_coral": {
        "name": "Sunset Amber Coral",
        "primary": "#ff7b54",
        "primary_dim": "rgba(255, 123, 84, 0.16)",
        "primary_glow": "rgba(255, 123, 84, 0.36)",
        "secondary": "#cc4b29",
        "bg_dark": "#140705",
        "bg_glass": "rgba(28, 12, 9, 0.84)",
        "bg_card": "rgba(44, 19, 14, 0.72)",
        "border": "#d95b38",
        "border_glow": "rgba(255, 123, 84, 0.45)",
        "text_main": "#fff0eb",
        "text_dim": "#c48a78",
        "accent": "#ff7b54",
        "success": "#00ff88",
        "warning": "#ffd166",
        "danger": "#ff2244"
    },
    "rose_nebula": {
        "name": "Sakura Rose Nebula",
        "primary": "#ff66c4",
        "primary_dim": "rgba(255, 102, 196, 0.16)",
        "primary_glow": "rgba(255, 102, 196, 0.36)",
        "secondary": "#b52881",
        "bg_dark": "#13040f",
        "bg_glass": "rgba(26, 8, 21, 0.84)",
        "bg_card": "rgba(42, 14, 34, 0.72)",
        "border": "#cc3d97",
        "border_glow": "rgba(255, 102, 196, 0.45)",
        "text_main": "#ffeaf7",
        "text_dim": "#be7ba5",
        "accent": "#ff66c4",
        "success": "#00ff88",
        "warning": "#ffb700",
        "danger": "#ff2e63"
    }
}

ACTIVE_THEME_KEY = "arc_cyan"


# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# =========================================================================================


def get_current_theme() -> Dict[str, str]:
    return THEMES.get(ACTIVE_THEME_KEY, THEMES["arc_cyan"])


def set_active_theme(key: str) -> None:
    global ACTIVE_THEME_KEY
    if key in THEMES:
        ACTIVE_THEME_KEY = key


_RGBA_RE = re.compile(
    r"^\s*rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})(?:\s*,\s*([0-9]*\.?[0-9]+))?\s*\)\s*$",
    re.IGNORECASE,
)


def parse_color(value: str, fallback: str = "#ffffff") -> QColor:
    """Parses '#RRGGBB', '#RGB', '#RRGGBBAA', 'rgb(r,g,b)', or 'rgba(r,g,b,a)' safely into QColor."""
    raw = str(value or "").strip()
    m = _RGBA_RE.match(raw)
    if m:
        r = max(0, min(255, int(m.group(1))))
        g = max(0, min(255, int(m.group(2))))
        b = max(0, min(255, int(m.group(3))))
        a_str = m.group(4)
        if a_str is None:
            a = 255
        else:
            a_val = float(a_str)
            a = int(round(a_val * 255.0)) if a_val <= 1.0 else int(round(a_val))
            a = max(0, min(255, a))
        return QColor(r, g, b, a)

    col = QColor(raw)
    if col.isValid():
        return col
    fb = QColor(fallback)
    return fb if fb.isValid() else QColor(255, 255, 255)


def get_qcolor(color_name: str) -> QColor:
    theme = get_current_theme()
    val = theme.get(color_name, "#ffffff")
    return parse_color(val, "#ffffff")


def build_global_stylesheet() -> str:
    """Generates complete CSS stylesheet for all widgets with glassmorphism and glowing accents."""
    t = get_current_theme()
    return f"""
    QWidget {{
        background-color: transparent;
        color: {t['text_main']};
        font-family: 'Segoe UI', 'Consolas', 'Arial', sans-serif;
        font-size: 13px;
        outline: none;
    }}

    QMainWindow {{
        background: qradialgradient(cx:0.5, cy:0.4, radius:0.85,
            stop:0 {t['bg_glass']}, stop:1 {t['bg_dark']});
    }}

    QFrame.glassCard {{
        background-color: {t['bg_card']};
        border: 1px solid {t['border']};
        border-radius: 10px;
    }}

    QFrame.glassCardGlow {{
        background-color: {t['bg_card']};
        border: 1.5px solid {t['primary']};
        border-radius: 10px;
    }}

    QPushButton {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 {t['primary_dim']}, stop:1 rgba(0, 0, 0, 0.35));
        color: {t['primary']};
        border: 1px solid {t['border']};
        border-radius: 6px;
        padding: 6px 14px;
        font-weight: bold;
        letter-spacing: 0.6px;
    }}

    QPushButton:hover {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 {t['primary_glow']}, stop:1 {t['primary_dim']});
        border: 1px solid {t['primary']};
        color: #ffffff;
    }}

    QPushButton:pressed {{
        background-color: {t['primary']};
        color: #000000;
    }}

    QPushButton.actionBtn {{
        background-color: {t['bg_card']};
        border: 1px solid {t['border']};
        border-radius: 6px;
        padding: 8px 12px;
        text-align: left;
    }}

    QPushButton.actionBtn:hover {{
        border: 1px solid {t['primary']};
        background-color: {t['primary_dim']};
    }}

    QLineEdit, QTextEdit, QPlainTextEdit {{
        background-color: rgba(3, 10, 18, 0.85);
        color: {t['text_main']};
        border: 1px solid {t['border']};
        border-radius: 6px;
        padding: 6px 10px;
        selection-background-color: {t['primary']};
        selection-color: #000000;
    }}

    QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
        border: 1px solid {t['primary']};
        background-color: rgba(5, 16, 28, 0.95);
    }}

    QDialog, QMessageBox {{
        background-color: {t['bg_dark']};
        color: {t['text_main']};
        border: 1px solid {t['border']};
    }}

    QMessageBox QLabel {{
        background-color: transparent;
        color: {t['text_main']};
    }}

    QMenu {{
        background-color: {t['bg_dark']};
        color: {t['text_main']};
        border: 1px solid {t['border']};
        border-radius: 8px;
        padding: 4px;
    }}

    QMenu::item {{
        background-color: transparent;
        color: {t['text_main']};
        padding: 6px 14px;
        border-radius: 4px;
    }}

    QMenu::item:selected {{
        background-color: {t['primary_dim']};
        color: {t['primary']};
    }}

    QMenu::separator {{
        height: 1px;
        background-color: {t['border']};
        margin: 4px 8px;
    }}

    QToolTip {{
        background-color: {t['bg_dark']};
        color: {t['text_main']};
        border: 1px solid {t['border']};
        padding: 4px 8px;
        border-radius: 4px;
    }}

    QTableWidget {{
        background-color: {t['bg_dark']};
        color: {t['text_main']};
        gridline-color: {t['border']};
        border: 1px solid {t['border']};
        border-radius: 6px;
        selection-background-color: {t['primary_dim']};
        selection-color: {t['text_main']};
    }}

    QTableWidget::item {{
        background-color: transparent;
        color: {t['text_main']};
        padding: 4px 6px;
    }}

    QTableWidget::item:selected {{
        background-color: {t['primary_dim']};
        color: {t['primary']};
    }}

    QHeaderView::section {{
        background-color: {t['bg_card']};
        color: {t['primary']};
        border: 1px solid {t['border']};
        padding: 5px 8px;
        font-weight: bold;
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 0px;
    }}

    QScrollBar::handle:vertical {{
        background: {t['secondary']};
        min-height: 20px;
        border-radius: 4px;
    }}

    QScrollBar::handle:vertical:hover {{
        background: {t['primary']};
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}

    QProgressBar {{
        border: 1px solid {t['border']};
        border-radius: 4px;
        text-align: center;
        background-color: rgba(0, 0, 0, 0.5);
        color: {t['text_main']};
        font-size: 11px;
    }}

    QProgressBar::chunk {{
        background-color: {t['primary']};
        border-radius: 3px;
    }}

    QTabWidget::pane {{
        border: 1px solid {t['border']};
        background: transparent;
        border-radius: 6px;
    }}

    QTabBar::tab {{
        background-color: {t['bg_card']};
        color: {t['text_dim']};
        border: 1px solid {t['border']};
        border-bottom: none;
        padding: 8px 18px;
        margin-right: 2px;
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
        font-weight: bold;
    }}

    QTabBar::tab:selected {{
        background-color: {t['primary_dim']};
        color: {t['primary']};
        border: 1px solid {t['primary']};
        border-bottom: none;
    }}

    QTabBar::tab:hover {{
        color: {t['text_main']};
    }}

    QCheckBox {{
        color: {t['text_main']};
        spacing: 8px;
    }}

    QCheckBox::indicator {{
        width: 15px;
        height: 15px;
        border: 1px solid {t['border']};
        border-radius: 3px;
        background-color: rgba(3, 10, 18, 0.85);
    }}

    QCheckBox::indicator:checked {{
        background-color: {t['primary']};
        border: 1px solid {t['primary']};
    }}

    QComboBox {{
        background-color: {t['bg_dark']};
        color: {t['text_main']};
        border: 1px solid {t['border']};
        border-radius: 6px;
        padding: 5px 10px;
    }}

    QComboBox QAbstractItemView {{
        background-color: {t['bg_dark']};
        color: {t['text_main']};
        border: 1px solid {t['border']};
        selection-background-color: {t['primary_dim']};
        selection-color: {t['primary']};
        outline: none;
    }}
    """
