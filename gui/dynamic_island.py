"""
JARVIS AI - Dynamic Island Edition
A lightweight, morphing obsidian glass Dynamic Island for Windows containing every
JARVIS feature inline (Chat, Deep Research Lab, Live Telemetry, Neural Memory, full Settings,
10 Live Themes, Transparency, First-Run Setup, Desktop Shortcut & Live Windows Pills).

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# =========================================================================================
"""

from __future__ import annotations

import math
import os
import re
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PyQt6.QtCore import QPoint, QRect, QRectF, Qt, QTimer, pyqtSignal, pyqtSlot
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QFont,
    QIcon,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QStackedWidget,
    QSystemTrayIcon,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

if sys.platform == "win32":
    import ctypes
    _USER32 = ctypes.windll.user32
else:
    ctypes = None
    _USER32 = None

try:
    import psutil
    HAVE_PSUTIL = True
except ImportError:
    HAVE_PSUTIL = False

from config import get_first_name, load_config, save_config, update_section
from core.audio_manager import GLOBAL_AUDIO_MANAGER
from core.dictation import GLOBAL_DICTATION
from core.engine import GLOBAL_ENGINE
from core.memory_matrix import GLOBAL_MEMORY
from core.safety_gate import GLOBAL_SAFETY_GATE
from core.stt_engine import GLOBAL_STT
from core.voice_engine import GLOBAL_VOICE
from core.wake_word import GLOBAL_WAKE
from gui.guide_overlay import GuideOverlay
from gui.image_popup import ImagePopup
from gui.theme_engine import THEMES, get_current_theme, parse_color, set_active_theme

_ROOT_DIR = Path(__file__).resolve().parent.parent
_REPORTS_DIR = _ROOT_DIR / "reports"
_TEMP_DIR = _ROOT_DIR / "config" / "temp"
_ICON_PATH = _ROOT_DIR / "assets" / "jarvis_icon.ico"

_MAX_REPORT_CHARS = 50_000
_ALT_PROVIDERS = ("openai", "groq", "deepseek", "anthropic")
_PROVIDER_KEY_LABELS: Dict[str, str] = {
    "openai": "OpenAI Key:",
    "groq": "Groq Key:",
    "deepseek": "DeepSeek Key:",
    "anthropic": "Anthropic Key:",
}

_SIZE_SCALES: Dict[str, float] = {
    "compact": 0.92,
    "normal": 1.00,
    "wide": 1.12,
}

# Base (width, height, radius)
_BASE_GEOMETRY: Dict[str, Tuple[float, float, float]] = {
    "compact": (214.0, 40.0, 20.0),
    "listening": (326.0, 48.0, 24.0),
    "thinking": (292.0, 46.0, 23.0),
    "hud_pill": (280.0, 46.0, 23.0),
    "speaking": (448.0, 96.0, 26.0),
    "alert": (456.0, 102.0, 26.0),
    "expanded": (568.0, 438.0, 26.0),
    "settings": (584.0, 548.0, 26.0),
    "memory": (548.0, 376.0, 26.0),
    "setup": (548.0, 464.0, 26.0),
    "lab": (576.0, 420.0, 26.0),
    "stats": (548.0, 344.0, 26.0),
}

_FIXED_HEIGHT_MODES = {"settings", "memory", "setup", "lab", "stats", "expanded"}
_STATIC_BANNER_MODES = {"speaking", "alert", "hud_pill"}

_SENSITIVE_KEYWORD_RE = re.compile(
    r"(?:\botp\b|\bverification\s+code\b|\bone[-\s]+time\s+password\b|"
    r"\bpasscode\b|\bpassword\b|\bauth(?:entication)?\s+code\b|\bsecurity\s+code\b|"
    r"\bcvv\b|\bapi[_\s-]?key\b|\bsecret\b|\bbearer\s+\S+|\baccess[_\s-]?token\b)",
    re.IGNORECASE,
)
_NUMERIC_OTP_RE = re.compile(r"^\d{4,8}$")
_TOKEN_PREFIX_RE = re.compile(
    r"(?:^|\s)(?:sk-[A-Za-z0-9_\-]{12,}|AIza[A-Za-z0-9_\-]{20,}|ghp_[A-Za-z0-9]{20,}|"
    r"github_pat_[A-Za-z0-9_]{20,}|xox[baprs]-[A-Za-z0-9\-]{12,}|AKIA[0-9A-Z]{16}|"
    r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,})",
)
_LONG_SECRET_RE = re.compile(r"^[A-Za-z0-9_\-+/=]{24,}$")
_REAL_NOTIF_RE = re.compile(r"\b(?:unread\s+)?notifications?\b|\bpopup\b", re.IGNORECASE)


def _system_drive_root() -> str:
    if sys.platform == "win32":
        drv = (os.environ.get("SystemDrive") or "C:").rstrip("\\/")
        cand = f"{drv}\\"
        if Path(cand).exists():
            return cand
    return "/"


def _hex_to_rgb(color_str: str, fallback: Tuple[int, int, int] = (5, 9, 14)) -> Tuple[int, int, int]:
    col = parse_color(color_str, "")
    if col.isValid():
        return col.red(), col.green(), col.blue()
    return fallback


def _is_sensitive_clipboard(text: str) -> bool:
    s = (text or "").strip()
    if not s:
        return False
    if _NUMERIC_OTP_RE.match(s):
        return True
    if _SENSITIVE_KEYWORD_RE.search(s) or _TOKEN_PREFIX_RE.search(s):
        return True
    if " " not in s and _LONG_SECRET_RE.match(s):
        has_upper = any(c.isupper() for c in s)
        has_lower = any(c.islower() for c in s)
        has_digit = any(c.isdigit() for c in s)
        if sum((has_upper, has_lower, has_digit)) >= 2:
            return True
    return False


def _capture_unique_screen_image() -> Optional[str]:
    """Captures the primary display into a unique temp file to prevent overwrite races."""
    _TEMP_DIR.mkdir(parents=True, exist_ok=True)
    out_path = _TEMP_DIR / f"explain_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.png"
    try:
        import mss
        from PIL import Image

        with mss.mss() as sct:
            monitor = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
            sct_img = sct.grab(monitor)
            img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
            img.save(out_path, format="PNG")
            return str(out_path)
    except Exception as mss_exc:
        try:
            from PIL import ImageGrab

            img = ImageGrab.grab()
            img.save(out_path, format="PNG")
            return str(out_path)
        except Exception as exc:
            print(f"[DynamicIsland] Screen capture failed (mss={mss_exc}, grab={exc})")
            return None


def _virtual_available_bounds() -> QRect:
    screens = QApplication.screens()
    if not screens:
        return QRect(0, 0, 1920, 1080)
    union = QRect()
    for sc in screens:
        union = union.united(sc.availableGeometry())
    return union


class _InlinePillCanvas(QWidget):
    """Paints the breathing Arc Reactor dot, waveform bars, clock, and live volume/battery/copy pills."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.mode = "compact"
        self.audio_level = 0.0
        self.phase = 0.0
        self.accent_hex = "#00f3ff"
        self.clock_text = time.strftime("%I:%M").lstrip("0")
        self.show_clock = True
        self.show_waveform = True
        self.pill_icon = ""
        self.pill_label = ""
        self.pill_progress: Optional[float] = None
        self.focus_active = False
        self.focus_label = ""
        self.focus_remaining = 0
        self.focus_total = 0

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        cy = h / 2.0
        accent = parse_color(self.accent_hex, "#00f3ff")

        if self.mode == "hud_pill":
            painter.setFont(QFont("Segoe UI Emoji", 12))
            painter.setPen(QColor("#ffffff"))
            painter.drawText(QRectF(14.0, 0.0, 28.0, h), Qt.AlignmentFlag.AlignCenter, self.pill_icon)

            if self.pill_progress is not None:
                painter.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
                painter.setPen(QColor("#eaf7fa"))
                painter.drawText(
                    QRectF(44.0, 0.0, 96.0, h),
                    Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                    self.pill_label,
                )

                bx, bw, bh = 142.0, max(60.0, w - 160.0), 7.0
                track = QPainterPath()
                track.addRoundedRect(QRectF(bx, cy - bh / 2.0, bw, bh), 3.5, 3.5)
                painter.fillPath(track, QBrush(QColor(255, 255, 255, 42)))

                fill_w = max(0.0, min(1.0, self.pill_progress)) * bw
                if fill_w > 1.0:
                    fill = QPainterPath()
                    fill.addRoundedRect(QRectF(bx, cy - bh / 2.0, fill_w, bh), 3.5, 3.5)
                    painter.fillPath(fill, QBrush(accent))
            else:
                painter.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
                painter.setPen(QColor("#eefaff"))
                painter.drawText(
                    QRectF(44.0, 0.0, w - 58.0, h),
                    Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                    self.pill_label,
                )
            return

        # Breathing mini Arc Reactor core
        core_x = 22.0
        pulse = 1.0 + 0.16 * math.sin(self.phase * 2.1) + self.audio_level * 0.45
        glow_r = 12.0 * pulse
        grad = QRadialGradient(core_x, cy, glow_r * 1.45)
        g_col = QColor(accent)
        g_col.setAlpha(155 if self.mode != "compact" else 112)
        grad.setColorAt(0.0, QColor(235, 253, 255, 225))
        grad.setColorAt(0.35, g_col)
        g_edge = QColor(accent)
        g_edge.setAlpha(0)
        grad.setColorAt(1.0, g_edge)
        painter.setBrush(QBrush(grad))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(core_x - glow_r, cy - glow_r, glow_r * 2, glow_r * 2))

        ring_pen = QPen(accent, 1.55)
        ring_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(ring_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        ring_r = 8.8
        if self.mode == "thinking":
            start_ang = int((-self.phase * 220.0) * 16)
            painter.drawArc(QRectF(core_x - ring_r, cy - ring_r, ring_r * 2, ring_r * 2), start_ang, 120 * 16)
            painter.drawArc(QRectF(core_x - ring_r, cy - ring_r, ring_r * 2, ring_r * 2), start_ang + 180 * 16, 120 * 16)
        else:
            painter.drawEllipse(QRectF(core_x - ring_r, cy - ring_r, ring_r * 2, ring_r * 2))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(240, 254, 255)))
        painter.drawEllipse(QRectF(core_x - 3.1, cy - 3.1, 6.2, 6.2))

        if self.mode == "compact":
            if self.focus_active and self.focus_total > 0:
                mins, secs = divmod(max(0, self.focus_remaining), 60)
                t_str = f"{mins:02d}:{secs:02d}"
                painter.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
                painter.setPen(QColor("#eaf8fc"))
                painter.drawText(
                    QRectF(40.0, 0.0, 62.0, h),
                    Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                    "JARVIS",
                )
                painter.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
                painter.setPen(accent)
                lbl_s = (self.focus_label or "Focus")[:8]
                painter.drawText(
                    QRectF(104.0, 0.0, w - 118.0, h),
                    Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                    f"⏱ {t_str} • {lbl_s}",
                )
                frac = max(0.0, min(1.0, float(self.focus_remaining) / float(max(1, self.focus_total))))
                bar_w = max(0.0, (w - 36.0) * frac)
                if bar_w > 1.0:
                    bar_p = QPainterPath()
                    bar_p.addRoundedRect(QRectF(18.0, h - 4.0, bar_w, 2.2), 1.1, 1.1)
                    painter.fillPath(bar_p, QBrush(accent))
                return

            painter.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
            painter.setPen(QColor("#eaf8fc"))
            painter.drawText(
                QRectF(42.0, 0.0, 74.0, h),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                "JARVIS",
            )
            if self.show_waveform:
                self._draw_bars(
                    painter, start_x=max(96.0, w * 0.49), cy=cy, count=5, max_h=12.0, active=False, accent=accent
                )
            if self.show_clock:
                painter.setFont(QFont("Consolas", 9))
                painter.setPen(QColor("#92b8c7"))
                painter.drawText(
                    QRectF(w - 58.0, 0.0, 44.0, h),
                    Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                    self.clock_text,
                )
        elif self.mode == "listening":
            painter.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
            painter.setPen(accent)
            painter.drawText(
                QRectF(42.0, 0.0, 96.0, h),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                "LISTENING",
            )
            bar_count = max(10, int((w - 156.0) / 5.5))
            self._draw_bars(painter, start_x=138.0, cy=cy, count=bar_count, max_h=24.0, active=True, accent=accent)
        elif self.mode == "thinking":
            painter.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
            painter.setPen(QColor("#e8f8fc"))
            dots = "." * (int(self.phase * 2.5) % 4)
            painter.drawText(
                QRectF(42.0, 0.0, 145.0, h),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                f"Thinking{dots}",
            )
            bar_count = max(6, int((w - 196.0) / 5.5))
            self._draw_bars(painter, start_x=180.0, cy=cy, count=bar_count, max_h=16.0, active=True, accent=accent)

    def _draw_bars(
        self, painter: QPainter, start_x: float, cy: float, count: int, max_h: float, active: bool, accent: QColor
    ) -> None:
        gap = 5.4 if active else 4.8
        bar_w = 2.7 if active else 2.2
        painter.setPen(Qt.PenStyle.NoPen)
        for i in range(count):
            wave = 0.5 + 0.5 * math.sin(self.phase * (4.2 if active else 1.8) + i * 0.65)
            amp = (0.18 + 0.82 * max(self.audio_level, 0.14 if active else 0.06)) * wave
            bh = max(3.0, amp * max_h)
            col = QColor(accent)
            col.setAlpha(235 if active else 150)
            painter.setBrush(QBrush(col))
            painter.drawRoundedRect(QRectF(start_x + i * gap, cy - bh / 2.0, bar_w, bh), 1.4, 1.4)


class JarvisDynamicIsland(QWidget):
    """Complete JARVIS assistant packed inside one morphing obsidian Dynamic Island."""

    sig_audio_level = pyqtSignal(float)
    sig_status = pyqtSignal(str)
    sig_chat_message = pyqtSignal(str, str)
    sig_tool_card = pyqtSignal(str, dict, object)
    sig_alert = pyqtSignal(str, str, str, str)
    sig_confirm_request = pyqtSignal(str, str, str)
    sig_confirm_hide = pyqtSignal(str)
    sig_snip_request = pyqtSignal(str)
    sig_guide_show = pyqtSignal(int, int, int, int, str, str, float)
    sig_guide_clear = pyqtSignal()
    sig_image_show = pyqtSignal(str, bytes, object, int)
    sig_image_clear = pyqtSignal()
    sig_focus_tick = pyqtSignal(bool, str, int, int)
    sig_shortcut_done = pyqtSignal(bool, str)
    sig_undo_done = pyqtSignal(bool, str)
    sig_screen_captured = pyqtSignal(str)

    def __init__(self):
        super().__init__(None)
        self.setWindowTitle("J.A.R.V.I.S. AI — Dynamic Island")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        cfg = load_config()
        ui_cfg = cfg.get("ui", {})
        isl_cfg = cfg.get("island", {})
        n_cfg = cfg.get("notifications", {})

        self._theme_key = ui_cfg.get("theme", "arc_cyan")
        if self._theme_key not in THEMES:
            self._theme_key = "arc_cyan"
        set_active_theme(self._theme_key)
        theme = get_current_theme()
        self._accent_hex = theme["primary"]
        self._bg_rgb = _hex_to_rgb(theme["bg_dark"])
        self._opacity = max(0.45, min(1.0, float(isl_cfg.get("opacity", 0.94))))
        self._size_preset = str(isl_cfg.get("size_preset", "normal"))
        self._border_glow = bool(isl_cfg.get("border_glow", True))
        self._show_clock = bool(isl_cfg.get("show_clock", True))
        self._show_waveform = bool(isl_cfg.get("show_waveform", True))
        self._detect_volume = bool(isl_cfg.get("detect_volume", True))
        self._detect_battery = bool(isl_cfg.get("detect_battery", True))
        self._detect_clipboard = bool(isl_cfg.get("detect_clipboard", True))
        self._hide_otp = bool(n_cfg.get("privacy_hide_otp", True))
        self._top_margin = max(0, min(40, int(isl_cfg.get("top_margin", 10))))
        self._system_drive = _system_drive_root()

        # Theme-tracked widget collections for complete live theme refresh
        self._themed_titles: List[QLabel] = []
        self._themed_inputs: List[QLineEdit] = []
        self._themed_combos: List[QComboBox] = []
        self._themed_scrolls: List[QScrollArea] = []
        self._themed_btns: List[QPushButton] = []
        self._themed_hi_btns: List[QPushButton] = []
        self._themed_micro_btns: List[QPushButton] = []

        # Per-provider key cache (prevents overwriting keys on provider switch)
        self._provider_keys: Dict[str, str] = {}
        self._current_alt_provider: str = "openai"
        self._settings_snapshot: Optional[Dict[str, object]] = None

        # Morph physics state
        self._mode = "compact"
        self._cur_w, self._cur_h, self._cur_r = self._target_dims("compact")
        self._tgt_w, self._tgt_h, self._tgt_r = self._cur_w, self._cur_h, self._cur_r
        self._user_offset_x = 0
        self._user_offset_y = 0
        self._drag_origin: Optional[QPoint] = None
        self._drag_moved = False

        # Runtime state
        self._phase = 0.0
        self._last_tick_mono = time.monotonic()
        self._audio_level = 0.0
        self._target_level = 0.0
        self._status_text = "STANDBY"
        self._last_reply = f"Hey {get_first_name()}! Tap me or say 'Hey Jarvis' anytime."
        self._active_alert: Optional[Tuple[str, str, str, str]] = None
        self._hovered = False
        self._is_pinned = False
        self._focus_active = False
        self._quitting = False
        self._snip_overlay = None
        self._guide_overlay = GuideOverlay()
        self._image_popup = ImagePopup()
        self._snip_launching = False
        self._screen_explain_launching = False
        self._pre_snip_mode: Optional[str] = None
        self._pending_snip_question = ""
        self._confirm_dialogs: Dict[str, QMessageBox] = {}
        self._confirm_responded: set[str] = set()
        self._clipboard_connected = False

        # Sensor baselines
        self._last_vol_pct: Optional[int] = None
        self._last_vol_muted: Optional[bool] = None
        self._vol_endpoint = None
        self._vol_com_inited = False
        self._vol_fail_count = 0
        self._vol_retry_after = 0.0
        self._last_level_ts = 0.0
        self._last_bat_plugged: Optional[bool] = None
        self._last_clip_text = ""

        self._collapse_timer = QTimer(self)
        self._collapse_timer.setSingleShot(True)
        self._collapse_timer.timeout.connect(self._auto_collapse)

        self._build_overlays()
        self._init_tray()
        self._connect_signals()
        self._apply_theme_styles()

        self.resize(int(round(self._cur_w)), int(round(self._cur_h)))
        self._reposition()
        self._sync_overlay_visibility()

        # Click-outside-to-collapse watcher (runs only while Island is visible & expanded)
        self._outside_was_down = False
        self._opened_at_mono = 0.0
        self._outside_timer = QTimer(self)
        self._outside_timer.setInterval(55)
        self._outside_timer.timeout.connect(self._check_outside_click)

        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._tick)
        self._anim_timer.start(self._anim_interval_for_mode(self._mode))

        self._info_timer = QTimer(self)
        self._info_timer.timeout.connect(self._refresh_sensors_and_clock)
        self._info_timer.start(1000)

        if not bool(isl_cfg.get("setup_completed", False)):
            self._open_inline_page("setup")

    # =========================================================================================
    # >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
    # =========================================================================================

    def _target_dims(self, mode: str) -> Tuple[float, float, float]:
        bw, bh, br = _BASE_GEOMETRY.get(mode, _BASE_GEOMETRY["compact"])
        if mode in _FIXED_HEIGHT_MODES:
            return bw, bh, br
        if mode == "compact" and getattr(self, "_focus_active", False):
            bw = 264.0
        sc = _SIZE_SCALES.get(self._size_preset, 1.0)
        return bw * sc, bh * sc, br

    def _anim_interval_for_mode(self, mode: str) -> int:
        if mode == "compact":
            return 80  # ~12.5 FPS gentle idle breathing
        return 16

    def _ensure_anim_running(self, interval_ms: Optional[int] = None) -> None:
        if self._quitting or not self.isVisible():
            return
        want = interval_ms if interval_ms is not None else self._anim_interval_for_mode(self._mode)
        if not self._anim_timer.isActive() or self._anim_timer.interval() != want:
            self._anim_timer.start(want)

    def _build_overlays(self) -> None:
        self._inline_canvas = _InlinePillCanvas(self)
        self._inline_canvas.accent_hex = self._accent_hex
        self._inline_canvas.show_clock = self._show_clock
        self._inline_canvas.show_waveform = self._show_waveform

        # Banner overlay for speaking / notification alerts
        self._banner = QWidget(self)
        self._banner.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        b_lay = QVBoxLayout(self._banner)
        b_lay.setContentsMargins(18, 12, 16, 12)
        b_lay.setSpacing(4)

        b_top = QHBoxLayout()
        self.lbl_banner_badge = self._plain_lbl("◈ J.A.R.V.I.S.")
        self.lbl_banner_badge.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        self._themed_titles.append(self.lbl_banner_badge)
        b_top.addWidget(self.lbl_banner_badge)
        b_top.addStretch()

        self.btn_banner_action = self._make_btn("Open", highlight=True)
        self.btn_banner_action.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_banner_action.clicked.connect(self._on_banner_action)
        b_top.addWidget(self.btn_banner_action)

        btn_bclose = self._make_micro_btn("×", 20)
        btn_bclose.clicked.connect(self._collapse_to_compact)
        b_top.addWidget(btn_bclose)
        b_lay.addLayout(b_top)

        self.lbl_banner_body = self._plain_lbl("")
        self.lbl_banner_body.setWordWrap(True)
        self.lbl_banner_body.setFont(QFont("Segoe UI", 9))
        self.lbl_banner_body.setStyleSheet("color: #eaf7fa;")
        b_lay.addWidget(self.lbl_banner_body, stretch=1)

        # Inline multi-page stack
        self._stack = QStackedWidget(self)
        self._stack.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._stack.addWidget(self._build_page_deck())      # 0: Command Deck & Full Chat
        self._stack.addWidget(self._build_page_settings())  # 1: Full Settings & Customizer
        self._stack.addWidget(self._build_page_memory())    # 2: Neural Memory
        self._stack.addWidget(self._build_page_setup())     # 3: First-Run Setup
        self._stack.addWidget(self._build_page_lab())       # 4: Research Lab
        self._stack.addWidget(self._build_page_stats())     # 5: Live Telemetry Stats

    def _build_page_deck(self) -> QWidget:
        page = QWidget()
        d_lay = QVBoxLayout(page)
        d_lay.setContentsMargins(16, 13, 16, 11)
        d_lay.setSpacing(8)

        dh = QHBoxLayout()
        dh.setSpacing(8)
        self.lbl_deck_title = self._plain_lbl("◈ J.A.R.V.I.S.")
        self.lbl_deck_title.setFont(QFont("Consolas", 10, QFont.Weight.Bold))
        self._themed_titles.append(self.lbl_deck_title)
        dh.addWidget(self.lbl_deck_title)

        self.lbl_deck_state = self._plain_lbl("STANDBY")
        self.lbl_deck_state.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        self.lbl_deck_state.setStyleSheet(
            "color: #00ff88; background: rgba(0,255,136,0.12); border-radius: 8px; padding: 2px 7px;"
        )
        dh.addWidget(self.lbl_deck_state)
        dh.addStretch()

        self.lbl_deck_telem = self._plain_lbl("CPU --% • RAM --%")
        self.lbl_deck_telem.setFont(QFont("Consolas", 8))
        self.lbl_deck_telem.setStyleSheet("color: #96bccb;")
        dh.addWidget(self.lbl_deck_telem)

        self.btn_pin = QPushButton("📌")
        self.btn_pin.setFixedSize(22, 22)
        self.btn_pin.setCheckable(True)
        self.btn_pin.setToolTip("Pin Island open (prevent outside-click minimize)")
        self.btn_pin.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_pin.clicked.connect(self._toggle_pin)
        dh.addWidget(self.btn_pin)

        btn_collapse = self._make_micro_btn("−", 22)
        btn_collapse.setToolTip("Collapse Island (keeps JARVIS running & speaking)")
        btn_collapse.clicked.connect(lambda: self._collapse_to_compact(stop_voice=False))
        dh.addWidget(btn_collapse)

        btn_quit = QPushButton("⏻")
        btn_quit.setFixedSize(22, 22)
        btn_quit.setToolTip("Quit JARVIS")
        btn_quit.setStyleSheet(
            "QPushButton { background: rgba(255,0,68,0.18); color: #ff6b8b; border: none; border-radius: 11px; font-size: 10px; } "
            "QPushButton:hover { background: #ff0044; color: #fff; }"
        )
        btn_quit.clicked.connect(self._quit_app)
        dh.addWidget(btn_quit)
        d_lay.addLayout(dh)

        self._chat_scroll = QScrollArea()
        self._chat_scroll.setWidgetResizable(True)
        self._chat_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._themed_scrolls.append(self._chat_scroll)
        self._chat_box = QWidget()
        self._chat_lay = QVBoxLayout(self._chat_box)
        self._chat_lay.setContentsMargins(10, 8, 10, 8)
        self._chat_lay.setSpacing(6)
        self._chat_lay.addStretch()
        self._chat_scroll.setWidget(self._chat_box)
        self._append_chat_bubble("assistant", self._last_reply)
        d_lay.addWidget(self._chat_scroll, stretch=1)

        cmd_row = QHBoxLayout()
        cmd_row.setSpacing(6)
        self.txt_cmd = self._make_input("Ask Jarvis anything, check alerts, or run a command...")
        self.txt_cmd.returnPressed.connect(self._submit_command)
        cmd_row.addWidget(self.txt_cmd, stretch=1)

        btn_send = self._make_btn("➤", highlight=True)
        btn_send.setFixedSize(34, 30)
        btn_send.clicked.connect(self._submit_command)
        cmd_row.addWidget(btn_send)

        btn_mic = self._make_btn("🎤")
        btn_mic.setFixedSize(34, 30)
        btn_mic.setToolTip("Listen Now")
        btn_mic.clicked.connect(lambda: self._run_quick("listen"))
        cmd_row.addWidget(btn_mic)

        self.btn_mute = self._make_btn("🔇" if GLOBAL_AUDIO_MANAGER.is_muted else "🔊")
        self.btn_mute.setFixedSize(34, 30)
        self.btn_mute.setToolTip("Unmute Mic" if GLOBAL_AUDIO_MANAGER.is_muted else "Mute Mic")
        self.btn_mute.clicked.connect(lambda: self._run_quick("mute"))
        cmd_row.addWidget(self.btn_mute)
        d_lay.addLayout(cmd_row)

        study_row = QHBoxLayout()
        study_row.setSpacing(6)
        btn_explain = self._make_btn("📖 Explain Screen", highlight=True)
        btn_explain.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_explain.setToolTip("Read your screen & explain the doubt simply")
        btn_explain.clicked.connect(lambda: self._run_quick("explain_screen"))
        study_row.addWidget(btn_explain, stretch=1)

        btn_snip = self._make_btn("✂ Snip & Explain", highlight=True)
        btn_snip.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_snip.setToolTip("Drag over any part of your screen to explain just that area")
        btn_snip.clicked.connect(lambda: self._run_quick("snip_explain"))
        study_row.addWidget(btn_snip, stretch=1)
        d_lay.addLayout(study_row)

        grid = QGridLayout()
        grid.setSpacing(5)
        self._quick_buttons: Dict[str, QPushButton] = {}
        quick_items = [
            ("🔔 Alerts", "alerts", 0, 0),
            ("🖐 Gesture", "hand_gesture", 0, 1),
            ("👁 Screen", "scan_screen", 0, 2),
            ("📷 Cam", "scan_camera", 0, 3),
            ("⚡ Diag", "diagnostics", 0, 4),
            ("↩ Undo", "undo", 0, 5),
            ("📰 Brief", "briefing", 1, 0),
            ("🔬 Lab", "lab", 1, 1),
            ("📊 Stats", "stats", 1, 2),
            ("🧠 Memory", "memory", 1, 3),
            ("⚙ Settings", "settings", 1, 4),
            ("📌 Shortcut", "shortcut", 1, 5),
            ("⏱ Focus", "focus_menu", 2, 0),
            ("🎯 Modes", "workflows_menu", 2, 1),
            ("🖼 Image", "web_image", 2, 2),
            ("📖 Guide", "guide_hint", 2, 3),
            ("✍ Dictate", "dictate_toggle", 2, 4),
            ("🔇 Quiet", "stop_voice", 2, 5),
        ]
        quick_tips = {
            "focus_menu": "Start or stop Focus Shield & study countdown timers",
            "workflows_menu": "Launch Study, Coding, Gaming, Chill & custom modes",
            "web_image": "Pop up a live web image or exact molecular structure (RAM-only)",
            "guide_hint": "Point out any button or icon on your screen",
            "dictate_toggle": "Start or stop live voice typing into any app",
            "stop_voice": "Kill switch: stop JARVIS speech immediately (Alt+Q)",
        }
        for label, act_key, r, c in quick_items:
            b = self._make_btn(label)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            if act_key in quick_tips:
                b.setToolTip(quick_tips[act_key])
            b.clicked.connect(lambda _ch=False, k=act_key: self._run_quick(k))
            self._quick_buttons[act_key] = b
            grid.addWidget(b, r, c)
        d_lay.addLayout(grid)

        lbl_attr = QLabel("JARVIS AI Dynamic Island • Made by Soumya shrichandani")
        lbl_attr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_attr.setFont(QFont("Consolas", 7))
        lbl_attr.setStyleSheet("color: rgba(180, 210, 222, 0.55);")
        d_lay.addWidget(lbl_attr)
        return page

    def _build_page_settings(self) -> QWidget:
        page = QWidget()
        root = QVBoxLayout(page)
        root.setContentsMargins(16, 12, 16, 12)
        root.setSpacing(8)

        hdr = QHBoxLayout()
        btn_back = self._make_btn("← Back")
        btn_back.clicked.connect(self._cancel_settings_preview)
        hdr.addWidget(btn_back)

        lbl_t = self._plain_lbl("⚙ SETTINGS & CUSTOMIZE")
        lbl_t.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        self._themed_titles.append(lbl_t)
        hdr.addWidget(lbl_t)
        hdr.addStretch()

        btn_save = self._make_btn("💾 Save", highlight=True)
        btn_save.clicked.connect(self._save_inline_settings)
        hdr.addWidget(btn_save)
        root.addLayout(hdr)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._themed_scrolls.append(scroll)

        body = QWidget()
        lay = QGridLayout(body)
        lay.setContentsMargins(2, 2, 10, 4)
        lay.setVerticalSpacing(7)
        lay.setHorizontalSpacing(10)
        lay.setColumnStretch(0, 0)
        lay.setColumnStretch(1, 1)

        r = 0

        # Theme picker + swatches
        lay.addWidget(self._small_lbl("Theme (10):"), r, 0)
        self.combo_theme = self._make_combo()
        self.combo_theme.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.combo_theme.setMinimumContentsLength(18)
        for k, v in THEMES.items():
            self.combo_theme.addItem(v["name"], k)
        self.combo_theme.currentIndexChanged.connect(self._preview_theme_live)
        lay.addWidget(self.combo_theme, r, 1)
        r += 1

        sw_row = QHBoxLayout()
        sw_row.setSpacing(6)
        for k, v in THEMES.items():
            sw = QPushButton("")
            sw.setFixedSize(20, 20)
            sw.setToolTip(v["name"])
            sw.setCursor(Qt.CursorShape.PointingHandCursor)
            sw.setStyleSheet(
                f"QPushButton {{ background: {v['primary']}; border: 1.5px solid rgba(255,255,255,0.65); border-radius: 10px; }}"
            )
            sw.clicked.connect(lambda _c=False, tk=k: self._pick_theme_key(tk))
            sw_row.addWidget(sw)
        sw_row.addStretch()
        lay.addLayout(sw_row, r, 0, 1, 2)
        r += 1

        self.lbl_op_val = self._small_lbl(f"Transparency ({int(self._opacity * 100)}%):")
        lay.addWidget(self.lbl_op_val, r, 0)
        self.slider_opacity = QSlider(Qt.Orientation.Horizontal)
        self.slider_opacity.setRange(45, 100)
        self.slider_opacity.valueChanged.connect(self._preview_opacity_live)
        lay.addWidget(self.slider_opacity, r, 1)
        r += 1

        lay.addWidget(self._small_lbl("Island Size:"), r, 0)
        self.combo_size = self._make_combo()
        self.combo_size.addItems(["compact", "normal", "wide"])
        lay.addWidget(self.combo_size, r, 1)
        r += 1

        self.lbl_margin_val = self._small_lbl(f"Top Offset ({self._top_margin}px):")
        lay.addWidget(self.lbl_margin_val, r, 0)
        self.slider_margin = QSlider(Qt.Orientation.Horizontal)
        self.slider_margin.setRange(0, 40)
        self.slider_margin.valueChanged.connect(self._preview_margin_live)
        lay.addWidget(self.slider_margin, r, 1)
        r += 1

        lay.addWidget(self._small_lbl("Your Name:"), r, 0)
        self.txt_set_name = self._make_input("What should I call you?")
        lay.addWidget(self.txt_set_name, r, 1)
        r += 1

        lay.addWidget(self._small_lbl("TTS Engine:"), r, 0)
        self.combo_set_tts = self._make_combo()
        self.combo_set_tts.addItems(["edgetts", "pyttsx3"])
        lay.addWidget(self.combo_set_tts, r, 1)
        r += 1

        lay.addWidget(self._small_lbl("Buddy Voice:"), r, 0)
        v_row = QHBoxLayout()
        v_row.setSpacing(6)
        self.combo_set_voice = self._make_combo()
        self.combo_set_voice.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.combo_set_voice.setMinimumContentsLength(16)
        for label, val in GLOBAL_VOICE.get_available_voices():
            self.combo_set_voice.addItem(label, val)
        v_row.addWidget(self.combo_set_voice, stretch=1)
        btn_tv = self._make_btn("🔊")
        btn_tv.setFixedSize(30, 26)
        btn_tv.setToolTip("Test Voice")
        btn_tv.clicked.connect(lambda: self._test_selected_voice(self.combo_set_voice, self.txt_set_name))
        v_row.addWidget(btn_tv)
        lay.addLayout(v_row, r, 1)
        r += 1

        lay.addWidget(self._small_lbl("STT Mode:"), r, 0)
        self.combo_set_stt_mode = self._make_combo()
        self.combo_set_stt_mode.addItems(["auto", "google", "gemini"])
        lay.addWidget(self.combo_set_stt_mode, r, 1)
        r += 1

        lay.addWidget(self._small_lbl("Microphone:"), r, 0)
        self.combo_set_mic = self._make_combo()
        self.combo_set_mic.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.combo_set_mic.setMinimumContentsLength(16)
        lay.addWidget(self.combo_set_mic, r, 1)
        r += 1

        lay.addWidget(self._small_lbl("LLM Provider:"), r, 0)
        self.combo_set_llm = self._make_combo()
        self.combo_set_llm.addItems(["gemini", "openai", "groq", "deepseek", "anthropic", "ollama", "lm_studio"])
        self.combo_set_llm.currentIndexChanged.connect(self._on_settings_provider_changed)
        lay.addWidget(self.combo_set_llm, r, 1)
        r += 1

        lay.addWidget(self._small_lbl("Default Model:"), r, 0)
        self.txt_set_model = self._make_input("Optional model override")
        lay.addWidget(self.txt_set_model, r, 1)
        r += 1

        lay.addWidget(self._small_lbl("Gemini Key:"), r, 0)
        self.txt_set_gemini = self._make_input("Stored locally only (also Vision/STT)")
        self.txt_set_gemini.setEchoMode(QLineEdit.EchoMode.Password)
        lay.addWidget(self.txt_set_gemini, r, 1)
        r += 1

        self.lbl_set_altkey = self._small_lbl("OpenAI Key:")
        lay.addWidget(self.lbl_set_altkey, r, 0)
        self.txt_set_altkey = self._make_input("Leave empty to clear key")
        self.txt_set_altkey.setEchoMode(QLineEdit.EchoMode.Password)
        lay.addWidget(self.txt_set_altkey, r, 1)
        r += 1

        lay.addWidget(self._small_lbl("Ollama URL:"), r, 0)
        self.txt_set_ollama_url = self._make_input("http://localhost:11434/v1")
        lay.addWidget(self.txt_set_ollama_url, r, 1)
        r += 1

        lay.addWidget(self._small_lbl("LM Studio URL:"), r, 0)
        self.txt_set_lmstudio_url = self._make_input("http://localhost:1234/v1")
        lay.addWidget(self.txt_set_lmstudio_url, r, 1)
        r += 1

        lay.addWidget(self._small_lbl("Ignored Apps:"), r, 0)
        self.txt_set_ignored = self._make_input("Comma-separated app names")
        lay.addWidget(self.txt_set_ignored, r, 1)
        r += 1

        # Feature toggles
        self.chk_glow = self._make_chk("Glowing border", self._border_glow)
        self.chk_clock = self._make_chk("Show clock in pill", self._show_clock)
        self.chk_wave = self._make_chk("Show mini waveform", self._show_waveform)
        self.chk_vol = self._make_chk("Volume change pill", self._detect_volume)
        self.chk_bat = self._make_chk("Battery / charger pill", self._detect_battery)
        self.chk_clip = self._make_chk("Clipboard copy pill", self._detect_clipboard)
        self.chk_n_enabled = self._make_chk("Enable notifications", True)
        self.chk_n_start = self._make_chk("Startup popup summary", True)
        self.chk_n_toast = self._make_chk("Live notification pills", True)
        self.chk_n_voice = self._make_chk("Speak new popups aloud", False)
        self.chk_n_otp = self._make_chk("Hide OTPs & secrets", True)
        self.chk_req_conf = self._make_chk("Confirm critical actions", False)
        self.chk_startup_briefing = self._make_chk("Startup news briefing", False)

        toggles = [
            self.chk_glow, self.chk_clock, self.chk_wave, self.chk_vol,
            self.chk_bat, self.chk_clip, self.chk_n_enabled, self.chk_n_start,
            self.chk_n_toast, self.chk_n_voice, self.chk_n_otp, self.chk_req_conf,
            self.chk_startup_briefing,
        ]
        for idx, chk in enumerate(toggles):
            lay.addWidget(chk, r + (idx // 2), idx % 2)
        r += (len(toggles) + 1) // 2

        scroll.setWidget(body)
        root.addWidget(scroll, stretch=1)

        foot = QHBoxLayout()
        foot.setSpacing(8)
        btn_shortcut = self._make_btn("📌 Create Desktop Shortcut", highlight=True)
        btn_shortcut.clicked.connect(lambda: self._run_quick("shortcut"))
        foot.addWidget(btn_shortcut)

        btn_setup = self._make_btn("🧙 Run Setup Again")
        btn_setup.clicked.connect(lambda: self._open_inline_page("setup"))
        foot.addWidget(btn_setup)
        foot.addStretch()
        root.addLayout(foot)

        self._load_settings_fields()
        return page

    def _populate_mic_combo(self, current_mic: str) -> None:
        self.combo_set_mic.blockSignals(True)
        self.combo_set_mic.clear()
        self.combo_set_mic.addItem("System Default", "")
        seen: set[str] = set()
        try:
            inputs, _outputs = GLOBAL_AUDIO_MANAGER.list_devices()
            for dev in inputs:
                name = str(dev.get("name") or "").strip()
                low = name.lower()
                if name and low not in seen:
                    seen.add(low)
                    self.combo_set_mic.addItem(name, name)
        except Exception as exc:
            print(f"[DynamicIsland] Mic list notice: {exc}")
        if current_mic:
            idx = self.combo_set_mic.findData(current_mic)
            if idx < 0:
                self.combo_set_mic.addItem(current_mic, current_mic)
                idx = self.combo_set_mic.findData(current_mic)
            if idx >= 0:
                self.combo_set_mic.setCurrentIndex(idx)
        else:
            self.combo_set_mic.setCurrentIndex(0)
        self.combo_set_mic.blockSignals(False)

    def _load_settings_fields(self) -> None:
        cfg = load_config()
        s_cfg = cfg.get("system", {})
        p_cfg = cfg.get("providers", {})
        v_cfg = cfg.get("voice", {})
        n_cfg = cfg.get("notifications", {})
        isl_cfg = cfg.get("island", {})

        self._provider_keys = {
            "openai": str(p_cfg.get("openai_api_key", "") or ""),
            "groq": str(p_cfg.get("groq_api_key", "") or ""),
            "deepseek": str(p_cfg.get("deepseek_api_key", "") or ""),
            "anthropic": str(p_cfg.get("anthropic_api_key", "") or ""),
        }

        ti = self.combo_theme.findData(self._theme_key)
        if ti >= 0:
            self.combo_theme.blockSignals(True)
            self.combo_theme.setCurrentIndex(ti)
            self.combo_theme.blockSignals(False)

        op_pct = int(round(self._opacity * 100))
        self.slider_opacity.blockSignals(True)
        self.slider_opacity.setValue(op_pct)
        self.slider_opacity.blockSignals(False)
        self.lbl_op_val.setText(f"Transparency ({op_pct}%):")

        self.combo_size.setCurrentText(str(isl_cfg.get("size_preset", self._size_preset)))

        self.slider_margin.blockSignals(True)
        self.slider_margin.setValue(self._top_margin)
        self.slider_margin.blockSignals(False)
        self.lbl_margin_val.setText(f"Top Offset ({self._top_margin}px):")

        self.txt_set_name.setText(str(s_cfg.get("user_name", "") or ""))
        self.combo_set_tts.setCurrentText(str(v_cfg.get("tts_provider", "edgetts") or "edgetts"))
        cur_v = str(v_cfg.get("edge_voice", "en-US-AndrewNeural") or "en-US-AndrewNeural")
        vi = self.combo_set_voice.findData(cur_v)
        if vi >= 0:
            self.combo_set_voice.setCurrentIndex(vi)

        stt_mode = str(v_cfg.get("stt_mode", "auto") or "auto").lower()
        if stt_mode not in ("auto", "google", "gemini"):
            stt_mode = "auto"
        self.combo_set_stt_mode.setCurrentText(stt_mode)
        self._populate_mic_combo(str(v_cfg.get("audio_input_device", "") or ""))

        prov = str(p_cfg.get("llm_provider", "gemini") or "gemini").lower()
        self.combo_set_llm.blockSignals(True)
        if self.combo_set_llm.findText(prov) >= 0:
            self.combo_set_llm.setCurrentText(prov)
        else:
            self.combo_set_llm.setCurrentText("gemini")
            prov = "gemini"
        self.combo_set_llm.blockSignals(False)

        self.txt_set_model.setText(str(p_cfg.get("default_model", "") or ""))
        self.txt_set_gemini.setText(str(p_cfg.get("gemini_api_key", "") or ""))
        self.txt_set_ollama_url.setText(str(p_cfg.get("ollama_base_url", "http://localhost:11434/v1") or ""))
        self.txt_set_lmstudio_url.setText(str(p_cfg.get("lm_studio_base_url", "http://localhost:1234/v1") or ""))

        self._current_alt_provider = prov if prov in _ALT_PROVIDERS else "openai"
        self._refresh_alt_key_input(prov)

        self.txt_set_ignored.setText(
            ", ".join(n_cfg.get("ignored_apps", ["Windows System", "NVIDIA", "Realtek", "Settings"]))
        )

        self.chk_glow.setChecked(self._border_glow)
        self.chk_clock.setChecked(self._show_clock)
        self.chk_wave.setChecked(self._show_waveform)
        self.chk_vol.setChecked(self._detect_volume)
        self.chk_bat.setChecked(self._detect_battery)
        self.chk_clip.setChecked(self._detect_clipboard)
        self.chk_n_enabled.setChecked(bool(n_cfg.get("enabled", True)))
        self.chk_n_start.setChecked(bool(n_cfg.get("announce_on_startup", True)))
        self.chk_n_toast.setChecked(bool(n_cfg.get("live_toast_alerts", True)))
        self.chk_n_voice.setChecked(bool(n_cfg.get("live_voice_alerts", False)))
        self.chk_n_otp.setChecked(bool(n_cfg.get("privacy_hide_otp", True)))
        self.chk_req_conf.setChecked(bool(s_cfg.get("require_confirmations", False)))
        try:
            from memory.config_manager import get_brief_enabled
            self.chk_startup_briefing.setChecked(bool(get_brief_enabled()))
        except Exception:
            self.chk_startup_briefing.setChecked(False)

    def _refresh_alt_key_input(self, selected_provider: str) -> None:
        if selected_provider in _ALT_PROVIDERS:
            self._current_alt_provider = selected_provider
            self.lbl_set_altkey.setText(_PROVIDER_KEY_LABELS[selected_provider])
            self.txt_set_altkey.setEnabled(True)
            self.txt_set_altkey.setPlaceholderText(f"{selected_provider.title()} API key (empty clears)")
            self.txt_set_altkey.setText(self._provider_keys.get(selected_provider, ""))
        else:
            self.lbl_set_altkey.setText("Provider Key:")
            self.txt_set_altkey.setEnabled(False)
            self.txt_set_altkey.setPlaceholderText("Not required for selected provider")
            self.txt_set_altkey.setText(self._provider_keys.get(self._current_alt_provider, ""))

    def _on_settings_provider_changed(self) -> None:
        if self.txt_set_altkey.isEnabled() and self._current_alt_provider in _ALT_PROVIDERS:
            self._provider_keys[self._current_alt_provider] = self.txt_set_altkey.text().strip()
        new_prov = self.combo_set_llm.currentText().strip().lower()
        self._refresh_alt_key_input(new_prov)

    def _build_page_memory(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(8)

        hdr = QHBoxLayout()
        btn_back = self._make_btn("← Back")
        btn_back.clicked.connect(lambda: self._open_inline_page("expanded"))
        hdr.addWidget(btn_back)
        lbl = self._plain_lbl("🧠 NEURAL MEMORY")
        lbl.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        self._themed_titles.append(lbl)
        hdr.addWidget(lbl)
        hdr.addStretch()
        lay.addLayout(hdr)

        add_row = QHBoxLayout()
        self.txt_mem_add = self._make_input("Add something for Jarvis to remember...")
        self.txt_mem_add.returnPressed.connect(self._add_memory_fact)
        add_row.addWidget(self.txt_mem_add, stretch=1)
        btn_add = self._make_btn("+ Add", highlight=True)
        btn_add.clicked.connect(self._add_memory_fact)
        add_row.addWidget(btn_add)
        lay.addLayout(add_row)

        self._mem_scroll = QScrollArea()
        self._mem_scroll.setWidgetResizable(True)
        self._mem_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._themed_scrolls.append(self._mem_scroll)
        self._mem_container = QWidget()
        self._mem_list_lay = QVBoxLayout(self._mem_container)
        self._mem_list_lay.setSpacing(5)
        self._mem_list_lay.setContentsMargins(0, 0, 4, 0)
        self._mem_scroll.setWidget(self._mem_container)
        lay.addWidget(self._mem_scroll, stretch=1)
        return page

    def _build_page_setup(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(20, 15, 20, 14)
        lay.setSpacing(9)

        t = self._plain_lbl("◈ WELCOME TO JARVIS DYNAMIC ISLAND")
        t.setFont(QFont("Consolas", 10, QFont.Weight.Bold))
        self._themed_titles.append(t)
        lay.addWidget(t)

        sub = QLabel("Quick setup — pick your name, theme, transparency & voice. Outside clicks won't close this while you copy your API key.")
        sub.setWordWrap(True)
        sub.setStyleSheet("color: #a9ccd8; font-size: 11px;")
        lay.addWidget(sub)

        grid = QGridLayout()
        grid.setVerticalSpacing(8)
        grid.setHorizontalSpacing(10)
        grid.setColumnStretch(1, 1)

        grid.addWidget(self._small_lbl("Your Name:"), 0, 0)
        self.txt_su_name = self._make_input("What should I call you?")
        grid.addWidget(self.txt_su_name, 0, 1)

        grid.addWidget(self._small_lbl("Pick Theme:"), 1, 0)
        self.combo_su_theme = self._make_combo()
        self.combo_su_theme.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.combo_su_theme.setMinimumContentsLength(16)
        for k, v in THEMES.items():
            self.combo_su_theme.addItem(v["name"], k)
        self.combo_su_theme.currentIndexChanged.connect(
            lambda: self._pick_theme_key(str(self.combo_su_theme.currentData()))
        )
        grid.addWidget(self.combo_su_theme, 1, 1)

        grid.addWidget(self._small_lbl("Transparency:"), 2, 0)
        self.slider_su_op = QSlider(Qt.Orientation.Horizontal)
        self.slider_su_op.setRange(45, 100)
        self.slider_su_op.valueChanged.connect(self._preview_opacity_live)
        grid.addWidget(self.slider_su_op, 2, 1)

        grid.addWidget(self._small_lbl("Buddy Voice:"), 3, 0)
        vr = QHBoxLayout()
        self.combo_su_voice = self._make_combo()
        self.combo_su_voice.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.combo_su_voice.setMinimumContentsLength(16)
        for label, val in GLOBAL_VOICE.get_available_voices():
            self.combo_su_voice.addItem(label, val)
        vr.addWidget(self.combo_su_voice, stretch=1)
        bt = self._make_btn("🔊")
        bt.setFixedSize(30, 26)
        bt.clicked.connect(lambda: self._test_selected_voice(self.combo_su_voice, self.txt_su_name))
        vr.addWidget(bt)
        grid.addLayout(vr, 3, 1)

        grid.addWidget(self._small_lbl("Gemini Key (opt):"), 4, 0)
        self.txt_su_key = self._make_input("Optional — offline commands work without a key")
        self.txt_su_key.setEchoMode(QLineEdit.EchoMode.Password)
        grid.addWidget(self.txt_su_key, 4, 1)

        self.chk_su_shortcut = self._make_chk("📌 Create Desktop Shortcut so JARVIS launches with 1 click", False)
        grid.addWidget(self.chk_su_shortcut, 5, 0, 1, 2)

        lay.addLayout(grid)
        lay.addStretch()

        row_btn = QHBoxLayout()
        btn_skip = self._make_btn("Skip for now")
        btn_skip.clicked.connect(lambda: self._finish_setup(save_fields=False))
        row_btn.addWidget(btn_skip)
        row_btn.addStretch()
        btn_go = self._make_btn("🚀 Launch Dynamic Island", highlight=True)
        btn_go.clicked.connect(lambda: self._finish_setup(save_fields=True))
        row_btn.addWidget(btn_go)
        lay.addLayout(row_btn)

        self._load_setup_fields()
        return page

    def _load_setup_fields(self) -> None:
        cfg = load_config()
        self.txt_su_name.setText(str(cfg.get("system", {}).get("user_name", "") or ""))
        ti = self.combo_su_theme.findData(self._theme_key)
        if ti >= 0:
            self.combo_su_theme.blockSignals(True)
            self.combo_su_theme.setCurrentIndex(ti)
            self.combo_su_theme.blockSignals(False)
        op_pct = int(round(self._opacity * 100))
        self.slider_su_op.blockSignals(True)
        self.slider_su_op.setValue(op_pct)
        self.slider_su_op.blockSignals(False)
        cur_v = str(cfg.get("voice", {}).get("edge_voice", "en-US-AndrewNeural") or "en-US-AndrewNeural")
        vi = self.combo_su_voice.findData(cur_v)
        if vi >= 0:
            self.combo_su_voice.setCurrentIndex(vi)
        self.txt_su_key.setText(str(cfg.get("providers", {}).get("gemini_api_key", "") or ""))

    def _build_page_lab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(8)

        hdr = QHBoxLayout()
        btn_back = self._make_btn("← Back")
        btn_back.clicked.connect(lambda: self._open_inline_page("expanded"))
        hdr.addWidget(btn_back)
        lbl = self._plain_lbl("🔬 RESEARCH LAB")
        lbl.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        self._themed_titles.append(lbl)
        hdr.addWidget(lbl)
        hdr.addStretch()
        btn_ref = self._make_btn("↻ Refresh")
        btn_ref.clicked.connect(self._reload_reports_list)
        hdr.addWidget(btn_ref)
        lay.addLayout(hdr)

        row = QHBoxLayout()
        self.txt_lab_topic = self._make_input("Enter a topic for deep research report...")
        self.txt_lab_topic.returnPressed.connect(self._run_research)
        row.addWidget(self.txt_lab_topic, stretch=1)
        btn_run = self._make_btn("🔬 Research", highlight=True)
        btn_run.clicked.connect(self._run_research)
        row.addWidget(btn_run)
        lay.addLayout(row)

        self.combo_reports = self._make_combo()
        self.combo_reports.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.combo_reports.setMinimumContentsLength(20)
        self.combo_reports.currentIndexChanged.connect(self._open_selected_report)
        lay.addWidget(self.combo_reports)

        self.txt_lab_view = QTextEdit()
        self.txt_lab_view.setReadOnly(True)
        self.txt_lab_view.setPlaceholderText("Saved Markdown reports appear here...")
        lay.addWidget(self.txt_lab_view, stretch=1)
        return page

    def _build_page_stats(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(18, 12, 18, 14)
        lay.setSpacing(10)

        hdr = QHBoxLayout()
        btn_back = self._make_btn("← Back")
        btn_back.clicked.connect(lambda: self._open_inline_page("expanded"))
        hdr.addWidget(btn_back)
        lbl = self._plain_lbl("📊 LIVE TELEMETRY")
        lbl.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        self._themed_titles.append(lbl)
        hdr.addWidget(lbl)
        hdr.addStretch()
        btn_diag = self._make_btn("⚡ Full Diag", highlight=True)
        btn_diag.clicked.connect(lambda: (self._open_inline_page("expanded"), self._run_quick("diagnostics")))
        hdr.addWidget(btn_diag)
        lay.addLayout(hdr)

        drive_label = self._system_drive.rstrip("\\/") or "/"
        self._stat_bars: Dict[str, QProgressBar] = {}
        self._stat_meta: Dict[str, QLabel] = {}
        for key, title in [
            ("cpu", "CPU Load"),
            ("ram", "Memory (RAM)"),
            ("disk", f"Disk ({drive_label})"),
            ("bat", "Battery"),
        ]:
            row = QHBoxLayout()
            row.addWidget(self._small_lbl(title))
            row.addStretch()
            meta = self._plain_lbl("--")
            meta.setStyleSheet("color: #9ec4d1; font-size: 10px;")
            row.addWidget(meta)
            lay.addLayout(row)

            bar = QProgressBar()
            bar.setRange(0, 100)
            lay.addWidget(bar)
            self._stat_bars[key] = bar
            self._stat_meta[key] = meta

        lay.addStretch()
        return page

    # ── Widget Factories & Dynamic Theme Styling ───────────────────────────────
    @staticmethod
    def _plain_lbl(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setTextFormat(Qt.TextFormat.PlainText)
        return lbl

    @staticmethod
    def _small_lbl(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setTextFormat(Qt.TextFormat.PlainText)
        lbl.setStyleSheet("color: #cce5ee; font-size: 11px;")
        return lbl

    @staticmethod
    def _make_chk(text: str, checked: bool) -> QCheckBox:
        c = QCheckBox(text)
        c.setChecked(checked)
        c.setStyleSheet("QCheckBox { color: #d8eef5; font-size: 10px; spacing: 6px; }")
        return c

    def _make_input(self, placeholder: str = "") -> QLineEdit:
        inp = QLineEdit()
        if placeholder:
            inp.setPlaceholderText(placeholder)
        self._themed_inputs.append(inp)
        return inp

    def _make_combo(self) -> QComboBox:
        cb = QComboBox()
        self._themed_combos.append(cb)
        return cb

    def _make_btn(self, text: str, highlight: bool = False) -> QPushButton:
        b = QPushButton(text)
        if highlight:
            self._themed_hi_btns.append(b)
        else:
            self._themed_btns.append(b)
        return b

    def _make_micro_btn(self, text: str, size: int) -> QPushButton:
        b = QPushButton(text)
        b.setFixedSize(size, size)
        self._themed_micro_btns.append(b)
        return b

    def _scroll_qss(self, t: Dict[str, str]) -> str:
        return (
            "QScrollArea { background: transparent; border: none; }"
            "QScrollBar:vertical { background: transparent; width: 6px; margin: 2px 0; }"
            f"QScrollBar::handle:vertical {{ background: {t['primary']}; min-height: 22px; border-radius: 3px; }}"
            "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }"
            "QScrollBar:horizontal { height: 0px; }"
        )

    def _input_qss(self, t: Dict[str, str]) -> str:
        return (
            f"QLineEdit {{ background: rgba(255,255,255,0.075); color: {t['text_main']}; "
            f"border: 1px solid rgba(255,255,255,0.20); border-radius: 12px; padding: 6px 11px; font-size: 11px; }} "
            f"QLineEdit:focus {{ border: 1px solid {t['primary']}; background: rgba(255,255,255,0.11); }}"
        )

    def _combo_qss(self, t: Dict[str, str]) -> str:
        return (
            f"QComboBox {{ background: {t['bg_dark']}; color: {t['text_main']}; "
            f"border: 1px solid {t['border']}; border-radius: 10px; padding: 4px 10px; font-size: 11px; }} "
            f"QComboBox QAbstractItemView {{ background: {t['bg_dark']}; color: {t['text_main']}; "
            f"border: 1px solid {t['border']}; selection-background-color: {t['primary_dim']}; "
            f"selection-color: {t['primary']}; outline: none; }}"
        )

    def _micro_icon_qss(self, t: Dict[str, str]) -> str:
        return (
            f"QPushButton {{ background: rgba(255,255,255,0.09); color: {t['text_main']}; "
            "border: none; border-radius: 11px; font-weight: bold; } "
            f"QPushButton:hover {{ background: {t['primary_dim']}; color: #fff; }}"
        )

    def _pill_btn_qss(self, t: Dict[str, str], highlight: bool = False) -> str:
        if highlight:
            return (
                f"QPushButton {{ background: {t['primary_dim']}; color: #ffffff; border: 1px solid {t['primary']}; "
                "border-radius: 12px; padding: 5px 8px; font-size: 10px; font-weight: bold; } "
                f"QPushButton:hover {{ background: {t['primary_glow']}; }}"
            )
        return (
            f"QPushButton {{ background: rgba(255,255,255,0.07); color: {t['text_main']}; "
            "border: 1px solid rgba(255,255,255,0.11); border-radius: 12px; padding: 5px 5px; "
            "font-size: 10px; font-weight: bold; } "
            f"QPushButton:hover {{ background: {t['primary_dim']}; border: 1px solid {t['primary']}; color: #fff; }}"
        )

    def _menu_qss(self, t: Dict[str, str]) -> str:
        return (
            f"QMenu {{ background: {t['bg_dark']}; color: {t['text_main']}; border: 1px solid {t['primary']}; "
            "border-radius: 8px; padding: 5px; } "
            f"QMenu::item {{ padding: 5px 12px; border-radius: 4px; }} "
            f"QMenu::item:selected {{ background: {t['primary_dim']}; color: {t['primary']}; }} "
            f"QMenu::separator {{ height: 1px; background: {t['border']}; margin: 4px 6px; }}"
        )

    def _apply_theme_styles(self) -> None:
        t = get_current_theme()
        self._accent_hex = t["primary"]
        self._bg_rgb = _hex_to_rgb(t["bg_dark"])
        self._inline_canvas.accent_hex = self._accent_hex

        title_qss = f"color: {t['primary']}; letter-spacing: 0.9px;"
        for lbl in self._themed_titles:
            lbl.setStyleSheet(title_qss)

        in_qss = self._input_qss(t)
        for inp in self._themed_inputs:
            inp.setStyleSheet(in_qss)

        cb_qss = self._combo_qss(t)
        for cb in self._themed_combos:
            cb.setStyleSheet(cb_qss)

        sc_qss = self._scroll_qss(t)
        for sc in self._themed_scrolls:
            if sc is self._chat_scroll:
                sc.setStyleSheet(
                    "QScrollArea { background: rgba(255,255,255,0.045); "
                    "border: 1px solid rgba(255,255,255,0.09); border-radius: 12px; }"
                    + sc_qss
                )
            else:
                sc.setStyleSheet(sc_qss)

        b_qss = self._pill_btn_qss(t, highlight=False)
        for b in self._themed_btns:
            b.setStyleSheet(b_qss)

        hi_qss = self._pill_btn_qss(t, highlight=True)
        for b in self._themed_hi_btns:
            b.setStyleSheet(hi_qss)

        mic_qss = self._micro_icon_qss(t)
        for b in self._themed_micro_btns:
            b.setStyleSheet(mic_qss)

        self.txt_lab_view.setStyleSheet(
            f"QTextEdit {{ background: rgba(255,255,255,0.045); color: {t['text_main']}; "
            "border: 1px solid rgba(255,255,255,0.10); border-radius: 10px; padding: 8px; font-size: 11px; }"
            + sc_qss
        )

        bar_qss = (
            "QProgressBar { background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.12); "
            f"border-radius: 7px; height: 18px; text-align: center; color: {t['text_main']}; "
            "font-size: 10px; font-weight: bold; }"
            f"QProgressBar::chunk {{ background: {t['primary']}; border-radius: 6px; }}"
        )
        for bar in self._stat_bars.values():
            bar.setStyleSheet(bar_qss)

        if hasattr(self, "_tray_menu") and self._tray_menu is not None:
            self._tray_menu.setStyleSheet(self._menu_qss(t))

        self._refresh_pin_style()
        self.update()

    # ── Tray & Signals ─────────────────────────────────────────────────────────
    def _init_tray(self) -> None:
        self._tray = QSystemTrayIcon(self)
        try:
            if not _ICON_PATH.exists():
                from create_shortcut import generate_jarvis_icon
                generate_jarvis_icon(_ICON_PATH)
            if _ICON_PATH.exists():
                self._tray.setIcon(QIcon(str(_ICON_PATH)))
        except Exception as exc:
            print(f"[DynamicIsland] Tray icon notice: {exc}")

        self._tray.setToolTip("J.A.R.V.I.S. AI Dynamic Island")
        self._tray_menu = QMenu(self)
        self._tray_menu.addAction("Expand Island", lambda: self._open_inline_page("expanded"))
        self._tray_menu.addAction("Settings & Customize", lambda: self._open_inline_page("settings"))
        self._tray_menu.addAction("Research Lab", lambda: self._open_inline_page("lab"))
        self._tray_menu.addAction("Live Telemetry", lambda: self._open_inline_page("stats"))
        self._tray_menu.addAction("Memory", lambda: self._open_inline_page("memory"))
        self._tray_menu.addAction("📌 Create Desktop Shortcut", lambda: self._run_quick("shortcut"))
        self._tray_menu.addAction("Run Setup Again", lambda: self._open_inline_page("setup"))
        self._tray_menu.addSeparator()
        self._tray_menu.addAction("Quit JARVIS", self._quit_app)
        self._tray.setContextMenu(self._tray_menu)
        self._tray.activated.connect(
            lambda r: self._open_inline_page("expanded")
            if r in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick)
            else None
        )
        if QSystemTrayIcon.isSystemTrayAvailable():
            self._tray.show()

    def _emit_confirm_show(self, title: str, details: str, request_id: str = "") -> None:
        self.sig_confirm_request.emit(str(title), str(details), str(request_id))

    def _connect_signals(self) -> None:
        self.sig_audio_level.connect(self._on_audio_level)
        self.sig_status.connect(self._on_status)
        self.sig_chat_message.connect(self._on_chat_message)
        self.sig_tool_card.connect(self._on_tool_card)
        self.sig_alert.connect(self._on_alert)
        self.sig_confirm_request.connect(self._show_confirm_dialog)
        self.sig_confirm_hide.connect(self._hide_confirm_dialog)
        self.sig_snip_request.connect(self._start_snip_explain)
        self.sig_guide_show.connect(self._guide_overlay.highlight_rect)
        self.sig_guide_clear.connect(self._guide_overlay.clear_guide)
        self.sig_image_show.connect(self._image_popup.show_streamed_image)
        self.sig_image_clear.connect(self._image_popup.hide_popup)
        self.sig_focus_tick.connect(self._on_focus_tick)
        self.sig_shortcut_done.connect(self._on_shortcut_done)
        self.sig_undo_done.connect(self._on_undo_done)
        self.sig_screen_captured.connect(self._on_screen_explain_captured)

        GLOBAL_AUDIO_MANAGER.add_level_callback(self.sig_audio_level.emit)
        GLOBAL_STT.add_level_callback(self.sig_audio_level.emit)
        GLOBAL_VOICE.add_viseme_callback(self.sig_audio_level.emit)
        GLOBAL_ENGINE.add_status_callback(self.sig_status.emit)
        GLOBAL_ENGINE.add_message_callback(self.sig_chat_message.emit)
        GLOBAL_ENGINE.add_tool_callback(self.sig_tool_card.emit)
        GLOBAL_ENGINE.add_alert_callback(self.sig_alert.emit)
        GLOBAL_ENGINE.add_snip_callback(self.sig_snip_request.emit)
        GLOBAL_ENGINE.add_guide_callback(self.sig_guide_show.emit)
        GLOBAL_ENGINE.add_guide_clear_callback(self.sig_guide_clear.emit)
        GLOBAL_ENGINE.add_image_callback(self.sig_image_show.emit)
        GLOBAL_ENGINE.add_image_clear_callback(self.sig_image_clear.emit)
        GLOBAL_ENGINE.add_focus_tick_callback(self.sig_focus_tick.emit)
        GLOBAL_SAFETY_GATE.register_gui_callbacks(
            show_cb=self._emit_confirm_show,
            hide_cb=self.sig_confirm_hide.emit,
        )

        cb = QApplication.clipboard()
        if cb is not None:
            cb.dataChanged.connect(self._on_clipboard_changed)
            self._clipboard_connected = True

    # ── Chat Bubbles, Memory, Lab & Telemetry Helpers ──────────────────────────
    def _append_chat_bubble(self, sender: str, text: str) -> None:
        is_user = sender.lower() == "user"
        lbl = self._plain_lbl(f"You: {text}" if is_user else text)
        lbl.setWordWrap(True)
        lbl.setFont(QFont("Segoe UI", 9 if not is_user else 8))
        if is_user:
            lbl.setStyleSheet("color: #8cc2d4; background: transparent; border: none; padding: 1px 2px;")
        else:
            lbl.setStyleSheet(
                "color: #f0fbff; background: rgba(255,255,255,0.055); border-radius: 8px; padding: 5px 8px; border: none;"
            )
        count = self._chat_lay.count()
        self._chat_lay.insertWidget(max(0, count - 1), lbl)
        while self._chat_lay.count() > 26:
            it = self._chat_lay.takeAt(0)
            if it and it.widget():
                it.widget().deleteLater()
        QTimer.singleShot(
            25,
            lambda: self._chat_scroll.verticalScrollBar().setValue(
                self._chat_scroll.verticalScrollBar().maximum()
            ),
        )

    def _reload_memory_list(self) -> None:
        while self._mem_list_lay.count():
            item = self._mem_list_lay.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()
        facts = GLOBAL_MEMORY.get_all_facts()
        if not facts:
            empty = self._plain_lbl("Nothing saved yet — add anything above and I'll remember it.")
            empty.setStyleSheet("color: #8cb2c0; font-size: 11px;")
            self._mem_list_lay.addWidget(empty)
        t = get_current_theme()
        micro_qss = self._micro_icon_qss(t)
        for entry in reversed(facts[-100:]):
            fact_id = entry.get("id")
            fact_txt = str(entry.get("fact", ""))
            row = QFrame()
            row.setStyleSheet("QFrame { background: rgba(255,255,255,0.05); border-radius: 8px; }")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(9, 5, 6, 5)
            lbl = self._plain_lbl(fact_txt)
            lbl.setWordWrap(True)
            lbl.setStyleSheet("color: #eaf7fa; font-size: 10px; background: transparent;")
            rl.addWidget(lbl, stretch=1)
            if fact_id is not None:
                btn_del = QPushButton("×")
                btn_del.setFixedSize(20, 20)
                btn_del.setStyleSheet(micro_qss)
                btn_del.clicked.connect(lambda _c=False, fid=fact_id: self._delete_memory_fact(fid))
                rl.addWidget(btn_del)
            self._mem_list_lay.addWidget(row)
        self._mem_list_lay.addStretch()

    def _add_memory_fact(self) -> None:
        txt = self.txt_mem_add.text().strip()
        if txt:
            GLOBAL_MEMORY.add_fact(txt)
            self.txt_mem_add.clear()
            self._reload_memory_list()

    def _delete_memory_fact(self, fact_id: int) -> None:
        try:
            GLOBAL_MEMORY.delete_fact(fact_id)
        except Exception as exc:
            print(f"[DynamicIsland] Memory delete error: {exc}")
        self._reload_memory_list()

    def _reload_reports_list(self) -> None:
        self.combo_reports.blockSignals(True)
        self.combo_reports.clear()
        if not _REPORTS_DIR.exists():
            self.combo_reports.blockSignals(False)
            self.txt_lab_view.setPlainText("No reports generated yet. Enter a topic above and click Research!")
            return
        files = sorted(_REPORTS_DIR.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not files:
            self.combo_reports.blockSignals(False)
            self.txt_lab_view.setPlainText("No reports generated yet. Enter a topic above and click Research!")
            return
        for f in files[:30]:
            self.combo_reports.addItem(f.name, str(f))
        self.combo_reports.blockSignals(False)
        self._open_selected_report()

    def _open_selected_report(self) -> None:
        p = self.combo_reports.currentData()
        if not p:
            return
        try:
            path = Path(p)
            content = path.read_text(encoding="utf-8", errors="replace")
            if len(content) > _MAX_REPORT_CHARS:
                content = (
                    content[:_MAX_REPORT_CHARS]
                    + f"\n\n---\n*Report truncated at {_MAX_REPORT_CHARS:,} characters. Full file: `{path}`*"
                )
            self.txt_lab_view.setMarkdown(content)
        except Exception as exc:
            self.txt_lab_view.setPlainText(f"Could not read report: {exc}")

    def _run_research(self) -> None:
        topic = self.txt_lab_topic.text().strip()
        if not topic:
            return
        self.txt_lab_topic.clear()
        self.txt_lab_view.setPlainText(f"Researching '{topic}'... Check back in a moment or click Refresh.")
        GLOBAL_ENGINE.process_command(f"deep research on {topic}", source="island_lab")

    def _update_telemetry_bars(self, bat=None) -> None:
        if not HAVE_PSUTIL:
            return
        try:
            cpu = int(round(psutil.cpu_percent(interval=None)))
            ram = psutil.virtual_memory()
            disk = psutil.disk_usage(self._system_drive)
            if bat is None:
                bat = psutil.sensors_battery()

            self._stat_bars["cpu"].setValue(cpu)
            self._stat_meta["cpu"].setText(f"{cpu}% ({psutil.cpu_count()} threads)")
            self._stat_bars["ram"].setValue(int(round(ram.percent)))
            self._stat_meta["ram"].setText(f"{ram.used / (1024**3):.1f} / {ram.total / (1024**3):.1f} GB")
            self._stat_bars["disk"].setValue(int(round(disk.percent)))
            self._stat_meta["disk"].setText(f"{disk.free / (1024**3):.0f} GB free")
            if bat:
                self._stat_bars["bat"].setValue(int(round(bat.percent)))
                self._stat_meta["bat"].setText(
                    f"{int(round(bat.percent))}% ({'Charging' if bat.power_plugged else 'Battery'})"
                )
            else:
                self._stat_bars["bat"].setValue(100)
                self._stat_meta["bat"].setText("AC Power")
        except Exception as exc:
            print(f"[DynamicIsland] Telemetry update warning: {exc}")

    # ── Live Customization & Snapshot/Revert ───────────────────────────────────
    def _capture_preview_snapshot(self) -> None:
        self._settings_snapshot = {
            "theme": self._theme_key,
            "opacity": self._opacity,
            "top_margin": self._top_margin,
        }

    def _revert_preview_snapshot(self) -> None:
        snap = self._settings_snapshot
        self._settings_snapshot = None
        if not snap:
            return
        self._opacity = float(snap["opacity"])
        self._top_margin = int(snap["top_margin"])
        self._pick_theme_key(str(snap["theme"]))
        self._sync_opacity_sliders(int(round(self._opacity * 100)))
        self.slider_margin.blockSignals(True)
        self.slider_margin.setValue(self._top_margin)
        self.slider_margin.blockSignals(False)
        self.lbl_margin_val.setText(f"Top Offset ({self._top_margin}px):")
        self._reposition()

    def _cancel_settings_preview(self) -> None:
        self._revert_preview_snapshot()
        self._open_inline_page("expanded")

    def _sync_opacity_sliders(self, val: int) -> None:
        if hasattr(self, "slider_opacity"):
            self.slider_opacity.blockSignals(True)
            self.slider_opacity.setValue(val)
            self.slider_opacity.blockSignals(False)
        if hasattr(self, "slider_su_op"):
            self.slider_su_op.blockSignals(True)
            self.slider_su_op.setValue(val)
            self.slider_su_op.blockSignals(False)
        if hasattr(self, "lbl_op_val"):
            self.lbl_op_val.setText(f"Transparency ({val}%):")

    def _pick_theme_key(self, key: str) -> None:
        if key not in THEMES:
            return
        self._theme_key = key
        set_active_theme(key)
        self._apply_theme_styles()
        for combo in (getattr(self, "combo_theme", None), getattr(self, "combo_su_theme", None)):
            if combo is None:
                continue
            ti = combo.findData(key)
            if ti >= 0 and combo.currentIndex() != ti:
                combo.blockSignals(True)
                combo.setCurrentIndex(ti)
                combo.blockSignals(False)

    def _preview_theme_live(self) -> None:
        k = self.combo_theme.currentData()
        if k:
            self._pick_theme_key(str(k))

    def _preview_opacity_live(self, val: int) -> None:
        self._opacity = max(0.45, min(1.0, val / 100.0))
        self._sync_opacity_sliders(val)
        self.update()

    def _preview_margin_live(self, val: int) -> None:
        self._top_margin = max(0, min(40, int(val)))
        self.lbl_margin_val.setText(f"Top Offset ({self._top_margin}px):")
        self._reposition()

    def _test_selected_voice(self, combo: QComboBox, name_edit: QLineEdit) -> None:
        raw = name_edit.text().strip() or get_first_name()
        first = raw.split()[0]
        v = combo.currentData()
        if v:
            GLOBAL_VOICE.set_voice(v)
        GLOBAL_VOICE.speak(f"Hey {first}! Checking how I sound — pretty chill, right?", priority=True)

    def _save_inline_settings(self) -> None:
        # Flush currently shown alternate provider key into dict before persisting
        if self.txt_set_altkey.isEnabled() and self._current_alt_provider in _ALT_PROVIDERS:
            self._provider_keys[self._current_alt_provider] = self.txt_set_altkey.text().strip()

        cfg = load_config()
        s_cfg = cfg.setdefault("system", {})
        name = self.txt_set_name.text().strip()
        if name:
            s_cfg["user_name"] = name
        s_cfg["require_confirmations"] = self.chk_req_conf.isChecked()

        cfg.setdefault("ui", {})["theme"] = self._theme_key

        prov = self.combo_set_llm.currentText().strip().lower()
        p_cfg = cfg.setdefault("providers", {})
        p_cfg["llm_provider"] = prov
        p_cfg["gemini_api_key"] = self.txt_set_gemini.text().strip()
        for ak in _ALT_PROVIDERS:
            p_cfg[f"{ak}_api_key"] = self._provider_keys.get(ak, "").strip()
        p_cfg["default_model"] = self.txt_set_model.text().strip()
        if self.txt_set_ollama_url.text().strip():
            p_cfg["ollama_base_url"] = self.txt_set_ollama_url.text().strip()
        if self.txt_set_lmstudio_url.text().strip():
            p_cfg["lm_studio_base_url"] = self.txt_set_lmstudio_url.text().strip()

        tts_p = self.combo_set_tts.currentText()
        v_cfg = cfg.setdefault("voice", {})
        v_cfg["tts_provider"] = tts_p
        GLOBAL_VOICE.set_provider(tts_p)
        sel_v = self.combo_set_voice.currentData()
        if sel_v:
            v_cfg["edge_voice"] = sel_v
            GLOBAL_VOICE.set_voice(sel_v)
        v_cfg["stt_mode"] = self.combo_set_stt_mode.currentText()
        v_cfg["audio_input_device"] = str(self.combo_set_mic.currentData() or "")

        self._size_preset = self.combo_size.currentText()
        self._border_glow = self.chk_glow.isChecked()
        self._show_clock = self.chk_clock.isChecked()
        self._show_waveform = self.chk_wave.isChecked()
        self._detect_volume = self.chk_vol.isChecked()
        self._detect_battery = self.chk_bat.isChecked()
        self._detect_clipboard = self.chk_clip.isChecked()
        self._hide_otp = self.chk_n_otp.isChecked()
        self._inline_canvas.show_clock = self._show_clock
        self._inline_canvas.show_waveform = self._show_waveform

        cfg.setdefault("island", {}).update(
            {
                "setup_completed": True,
                "opacity": round(self._opacity, 2),
                "size_preset": self._size_preset,
                "border_glow": self._border_glow,
                "show_clock": self._show_clock,
                "show_waveform": self._show_waveform,
                "detect_volume": self._detect_volume,
                "detect_battery": self._detect_battery,
                "detect_clipboard": self._detect_clipboard,
                "top_margin": self._top_margin,
            }
        )
        ignored = [x.strip() for x in self.txt_set_ignored.text().split(",") if x.strip()]
        cfg.setdefault("notifications", {}).update(
            {
                "enabled": self.chk_n_enabled.isChecked(),
                "announce_on_startup": self.chk_n_start.isChecked(),
                "live_toast_alerts": self.chk_n_toast.isChecked(),
                "live_voice_alerts": self.chk_n_voice.isChecked(),
                "privacy_hide_otp": self._hide_otp,
                "ignored_apps": ignored,
            }
        )
        save_config(cfg)
        try:
            brief_on = self.chk_startup_briefing.isChecked()
            from memory.config_manager import save_brief_enabled
            from core.routines.desktop import set_builtin_enabled
            save_brief_enabled(brief_on)
            set_builtin_enabled("briefing", brief_on)
        except Exception as exc:
            print(f"[DynamicIsland] Startup briefing toggle notice: {exc}")
        reload_fn = getattr(GLOBAL_STT, "reload_config", None) or getattr(GLOBAL_STT, "_reload_voice_config", None)
        if callable(reload_fn):
            try:
                reload_fn()
            except Exception as exc:
                print(f"[DynamicIsland] STT reload notice: {exc}")

        self._settings_snapshot = None
        self._open_inline_page("expanded")

    def _finish_setup(self, save_fields: bool) -> None:
        if save_fields:
            cfg = load_config()
            nm = self.txt_su_name.text().strip()
            if nm:
                cfg.setdefault("system", {})["user_name"] = nm
            cfg.setdefault("ui", {})["theme"] = self._theme_key
            cfg.setdefault("providers", {})["gemini_api_key"] = self.txt_su_key.text().strip()
            v = self.combo_su_voice.currentData()
            if v:
                cfg.setdefault("voice", {})["edge_voice"] = v
                GLOBAL_VOICE.set_voice(v)
            cfg.setdefault("island", {}).update(
                {
                    "opacity": round(self._opacity, 2),
                    "setup_completed": True,
                }
            )
            save_config(cfg)
        try:
            brief_on = self.chk_startup_briefing.isChecked()
            from memory.config_manager import save_brief_enabled
            from core.routines.desktop import set_builtin_enabled
            save_brief_enabled(brief_on)
            set_builtin_enabled("briefing", brief_on)
        except Exception as exc:
            print(f"[DynamicIsland] Startup briefing toggle notice: {exc}")
            self._settings_snapshot = None
            if self.chk_su_shortcut.isChecked():
                self._run_quick("shortcut")
        else:
            self._revert_preview_snapshot()
            update_section("island", {"setup_completed": True})
        self._open_inline_page("expanded")

    # ── Live Sensors ───────────────────────────────────────────────────────────
    def _show_hud_pill(self, icon: str, label: str, progress: Optional[float] = None, ms: int = 2300) -> None:
        if self._mode in _FIXED_HEIGHT_MODES or self._mode in ("speaking", "alert"):
            return
        self._inline_canvas.pill_icon = icon
        self._inline_canvas.pill_label = label
        self._inline_canvas.pill_progress = progress
        self._set_mode("hud_pill", auto_collapse_ms=ms)

    def _on_clipboard_changed(self) -> None:
        if not self._detect_clipboard:
            return
        try:
            cb = QApplication.clipboard()
            txt = (cb.text() or "").strip() if cb is not None else ""
            if txt and txt != self._last_clip_text:
                self._last_clip_text = txt
                hide_secrets = bool(load_config().get("notifications", {}).get("privacy_hide_otp", self._hide_otp))
                if hide_secrets and _is_sensitive_clipboard(txt):
                    self._show_hud_pill("🔒", "Copied: •••••• (hidden)", progress=None, ms=2200)
                else:
                    preview = " ".join(txt.split())[:26]
                    self._show_hud_pill("📋", f"Copied: {preview}", progress=None, ms=2200)
        except Exception as exc:
            print(f"[DynamicIsland] Clipboard notice: {exc}")

    def _poll_volume(self) -> None:
        if sys.platform != "win32" or not self._detect_volume:
            return
        now = time.monotonic()
        if now < self._vol_retry_after:
            return
        try:
            if self._vol_endpoint is None:
                from ctypes import POINTER, cast
                import comtypes
                from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

                if not self._vol_com_inited:
                    try:
                        comtypes.CoInitialize()
                    except OSError:
                        pass
                    self._vol_com_inited = True

                devs = AudioUtilities.GetSpeakers()
                if hasattr(devs, "EndpointVolume"):
                    self._vol_endpoint = devs.EndpointVolume
                else:
                    iface = devs.Activate(IAudioEndpointVolume._iid_, comtypes.CLSCTX_ALL, None)
                    self._vol_endpoint = cast(iface, POINTER(IAudioEndpointVolume))

            pct = int(round(self._vol_endpoint.GetMasterVolumeLevelScalar() * 100))
            muted = bool(self._vol_endpoint.GetMute())
            self._vol_fail_count = 0
            self._vol_retry_after = 0.0
            if self._last_vol_pct is not None and (pct != self._last_vol_pct or muted != self._last_vol_muted):
                if muted:
                    self._show_hud_pill("🔇", "Muted", progress=0.0, ms=2100)
                else:
                    icon = "🔊" if pct >= 50 else ("🔉" if pct > 0 else "🔈")
                    self._show_hud_pill(icon, f"Vol {pct}%", progress=pct / 100.0, ms=2100)
            self._last_vol_pct = pct
            self._last_vol_muted = muted
        except Exception as exc:
            self._vol_fail_count += 1
            self._vol_endpoint = None
            backoff = min(30.0, 2.0 ** min(self._vol_fail_count, 5))
            self._vol_retry_after = now + backoff
            if self._vol_fail_count == 1:
                print(f"[DynamicIsland] Volume endpoint reset ({exc}); retrying in {backoff:.0f}s.")

    def _poll_battery(self, bat=None) -> None:
        if not HAVE_PSUTIL or not self._detect_battery:
            return
        try:
            if bat is None:
                bat = psutil.sensors_battery()
            if not bat:
                return
            plugged = bool(bat.power_plugged)
            pct = int(round(bat.percent))
            if self._last_bat_plugged is not None and plugged != self._last_bat_plugged:
                icon = "🔌" if plugged else "🔋"
                lbl = f"Charging • {pct}%" if plugged else f"Battery • {pct}%"
                self._show_hud_pill(icon, lbl, progress=pct / 100.0, ms=3000)
            self._last_bat_plugged = plugged
        except Exception as exc:
            print(f"[DynamicIsland] Battery poll notice: {exc}")

    # ── Morphing & Positioning ─────────────────────────────────────────────────
    def _open_inline_page(self, mode: str) -> None:
        idx_map = {"expanded": 0, "settings": 1, "memory": 2, "setup": 3, "lab": 4, "stats": 5}
        if mode == "settings":
            self._capture_preview_snapshot()
            self._load_settings_fields()
        elif mode == "setup":
            self._capture_preview_snapshot()
            self._load_setup_fields()
        elif mode == "memory":
            self._reload_memory_list()
        elif mode == "lab":
            self._reload_reports_list()
        elif mode == "stats":
            self._update_telemetry_bars()
        if mode in idx_map:
            self._stack.setCurrentIndex(idx_map[mode])
        self._set_mode(mode)

    def _set_mode(self, mode: str, auto_collapse_ms: int = 0) -> None:
        if mode not in _BASE_GEOMETRY:
            mode = "compact"
        self._mode = mode
        self._tgt_w, self._tgt_h, self._tgt_r = self._target_dims(mode)
        self._inline_canvas.mode = mode
        self._sync_overlay_visibility()
        self._ensure_anim_running(16)
        self.update()
        if auto_collapse_ms > 0:
            self._collapse_timer.start(auto_collapse_ms)
        else:
            self._collapse_timer.stop()
        if mode == "expanded":
            self.activateWindow()
            self.txt_cmd.setFocus()
        if mode in _FIXED_HEIGHT_MODES:
            self._opened_at_mono = time.monotonic()
            self._outside_was_down = False
            if not self._outside_timer.isActive():
                self._outside_timer.start()
        elif self._outside_timer.isActive():
            self._outside_timer.stop()

    def _refresh_pin_style(self) -> None:
        if not hasattr(self, "btn_pin"):
            return
        t = get_current_theme()
        if self._is_pinned:
            self.btn_pin.setChecked(True)
            self.btn_pin.setToolTip("Pinned open — click to allow outside-click collapse")
            self.btn_pin.setStyleSheet(
                f"QPushButton {{ background: {t['primary']}; color: #041018; border: 1px solid {t['primary']}; "
                "border-radius: 11px; font-weight: bold; } "
                "QPushButton:hover { border: 1px solid #ffffff; }"
            )
        else:
            self.btn_pin.setChecked(False)
            self.btn_pin.setToolTip("Pin Island open (prevent outside-click minimize)")
            self.btn_pin.setStyleSheet(self._micro_icon_qss(t))

    def _set_pinned(self, pinned: bool) -> None:
        self._is_pinned = bool(pinned)
        self._refresh_pin_style()

    def _toggle_pin(self) -> None:
        self._set_pinned(not self._is_pinned)

    def _check_outside_click(self) -> None:
        """Collapses the expanded Dynamic Island when clicking outside it (unless pinned or in setup)."""
        if not self.isVisible() or self._mode not in _FIXED_HEIGHT_MODES:
            self._outside_timer.stop()
            return
        if self._is_pinned or self._mode == "setup":
            self._outside_was_down = False
            return
        if time.monotonic() - self._opened_at_mono < 0.28:
            return
        if (
            self._snip_overlay is not None
            or self._snip_launching
            or self._screen_explain_launching
            or self._confirm_dialogs
            or QApplication.activePopupWidget() is not None
            or QApplication.activeModalWidget() is not None
        ):
            return
        if _USER32 is None:
            return
        try:
            is_down = bool(_USER32.GetAsyncKeyState(0x01) & 0x8000)
        except Exception as exc:
            print(f"[DynamicIsland] Outside-click check error: {exc}")
            return
        if is_down and not self._outside_was_down:
            if not self.frameGeometry().contains(QCursor.pos()):
                self._outside_timer.stop()
                self._collapse_to_compact(stop_voice=False)
        self._outside_was_down = is_down

    def _sync_overlay_visibility(self) -> None:
        self._inline_canvas.setVisible(self._mode in ("compact", "listening", "thinking", "hud_pill"))
        self._banner.setVisible(self._mode in ("speaking", "alert"))
        self._stack.setVisible(self._mode in _FIXED_HEIGHT_MODES)

    def _reposition(self) -> None:
        primary = QApplication.primaryScreen()
        if not primary:
            return
        p_geo = primary.availableGeometry()
        v_geo = _virtual_available_bounds()
        base_x = p_geo.left() + (p_geo.width() - self.width()) // 2
        base_y = p_geo.top() + self._top_margin
        raw_x = base_x + self._user_offset_x
        raw_y = base_y + self._user_offset_y

        # Clamp within the full multi-monitor union and keep offsets bounded to real position
        x = max(v_geo.left() + 6, min(raw_x, v_geo.right() - self.width() - 6))
        y = max(v_geo.top() + 4, min(raw_y, v_geo.bottom() - self.height() - 6))
        self._user_offset_x = x - base_x
        self._user_offset_y = y - base_y
        self.move(x, y)

    def _tick(self) -> None:
        now = time.monotonic()
        dt = max(0.008, min(0.1, now - self._last_tick_mono))
        self._last_tick_mono = now
        self._phase += dt * 3.4
        self._audio_level += (self._target_level - self._audio_level) * 0.28

        dw = self._tgt_w - self._cur_w
        dh = self._tgt_h - self._cur_h
        dr = self._tgt_r - self._cur_r
        morphing = abs(dw) > 0.3 or abs(dh) > 0.3 or abs(dr) > 0.2
        if morphing:
            ease = 0.28
            self._cur_w += dw * ease
            self._cur_h += dh * ease
            self._cur_r += dr * ease
            iw, ih = max(120, int(round(self._cur_w))), max(34, int(round(self._cur_h)))
            self.resize(iw, ih)
            self._inline_canvas.setGeometry(0, 0, iw, ih)
            self._banner.setGeometry(0, 0, iw, ih)
            self._stack.setGeometry(0, 0, iw, ih)
            self._reposition()
        else:
            self._cur_w, self._cur_h, self._cur_r = self._tgt_w, self._tgt_h, self._tgt_r

        self._inline_canvas.phase = self._phase
        self._inline_canvas.audio_level = self._audio_level

        if self._inline_canvas.isVisible() and self._mode != "hud_pill":
            self._inline_canvas.update()
        if morphing or self._mode in ("compact", "listening", "thinking"):
            self.update()
            want_ms = self._anim_interval_for_mode(self._mode)
            if not morphing and self._anim_timer.interval() != want_ms:
                self._anim_timer.setInterval(want_ms)
        elif self._mode in _FIXED_HEIGHT_MODES or self._mode in _STATIC_BANNER_MODES:
            # Morph finished on a static page/banner — pause animation timer until next transition
            self._anim_timer.stop()

    def _refresh_sensors_and_clock(self) -> None:
        self._inline_canvas.clock_text = time.strftime("%I:%M").lstrip("0")
        bat = None
        if HAVE_PSUTIL:
            try:
                cpu = psutil.cpu_percent(interval=None)
                ram = psutil.virtual_memory().percent
                bat = psutil.sensors_battery()
                b_txt = f" • BAT {bat.percent:.0f}%" if bat else ""
                self.lbl_deck_telem.setText(f"CPU {cpu:.0f}% • RAM {ram:.0f}%{b_txt}")
                if self._mode == "stats":
                    self._update_telemetry_bars(bat=bat)
            except Exception as exc:
                print(f"[DynamicIsland] Sensor tick notice: {exc}")
        self._poll_volume()
        self._poll_battery(bat=bat)

    def _collapse_to_compact(self, stop_voice: bool = False) -> None:
        self._active_alert = None
        is_speaking = bool(getattr(GLOBAL_ENGINE, "is_speaking", self._status_text == "VOCALIZING"))
        if stop_voice and is_speaking:
            GLOBAL_VOICE.stop()
        self._set_mode("compact")

    def _auto_collapse(self) -> None:
        if self._hovered or self._mode in _FIXED_HEIGHT_MODES:
            return
        self._active_alert = None
        self._set_mode("compact")

    # ── Engine Slots ───────────────────────────────────────────────────────────
    @pyqtSlot(float)
    def _on_audio_level(self, level: float) -> None:
        clamped = max(0.0, min(1.0, float(level)))
        now = time.monotonic()
        # Never drop trailing 0.0 when speech stops
        if clamped > 0.0 and (now - self._last_level_ts) < 0.045:
            return
        self._last_level_ts = now
        self._target_level = clamped

    @pyqtSlot(bool, str, int, int)
    def _on_focus_tick(self, active: bool, label: str, remaining_s: int, total_s: int) -> None:
        was = self._focus_active
        self._focus_active = bool(active)
        self._inline_canvas.focus_active = bool(active)
        self._inline_canvas.focus_label = str(label or "Focus")
        self._inline_canvas.focus_remaining = int(remaining_s)
        self._inline_canvas.focus_total = int(total_s)
        if self._mode == "compact" and was != self._focus_active:
            self._tgt_w, self._tgt_h, self._tgt_r = self._target_dims("compact")
            self._ensure_anim_running(16)
        self._inline_canvas.update()

    @pyqtSlot(str)
    def _on_status(self, status: str) -> None:
        up = (status or "").upper()
        self._status_text = up
        if GLOBAL_AUDIO_MANAGER.is_muted:
            self.lbl_deck_state.setText("MUTED")
        elif "DICTAT" in up:
            self.lbl_deck_state.setText("LIVE TYPING")
        elif "LISTEN" in up:
            self.lbl_deck_state.setText("LISTENING")
        elif "VOCAL" in up:
            self.lbl_deck_state.setText("SPEAKING")
        elif "THINK" in up:
            self.lbl_deck_state.setText("THINKING")
        else:
            self.lbl_deck_state.setText(up[:14])

        if "VOCAL" not in up:
            self._target_level = 0.0

        if self._mode in _FIXED_HEIGHT_MODES:
            return
        if "DICTAT" in up:
            self._collapse_timer.stop()
            self.lbl_banner_badge.setStyleSheet(f"color: {self._accent_hex}; letter-spacing: 0.9px;")
            self.lbl_banner_badge.setText("◈ J.A.R.V.I.S. • LIVE TYPING")
            self.lbl_banner_body.setText("Focus any text box and speak — say 'stop dictation' or tap Esc twice to finish.")
            self.btn_banner_action.setText("Stop")
            self._set_mode("speaking")
        elif "THINK" in up:
            self._set_mode("thinking")
        elif "VOCAL" in up:
            if self._mode == "alert" and self._active_alert and self._active_alert[3].lower() == "critical":
                return
            self.lbl_banner_badge.setStyleSheet(f"color: {self._accent_hex}; letter-spacing: 0.9px;")
            self.lbl_banner_badge.setText("◈ J.A.R.V.I.S. • SPEAKING")
            self.lbl_banner_body.setText(self._last_reply[:165] + ("…" if len(self._last_reply) > 165 else ""))
            self.btn_banner_action.setText("🔇 Stop")
            self.btn_banner_action.setToolTip("Silence JARVIS immediately (Alt+Q or Esc×2)")
            self._set_mode("speaking")
        elif "LISTEN" in up and self._mode not in ("alert", "speaking"):
            self._set_mode("listening")
        elif self._mode in ("listening", "thinking"):
            self._set_mode("compact")
        elif self._mode == "speaking":
            self._collapse_timer.start(4500)

    @pyqtSlot(str, str)
    def _on_chat_message(self, sender: str, text: str) -> None:
        lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in (text or "").splitlines()]
        clean = "\n".join(lines).strip()
        clean = re.sub(r"\n{3,}", "\n\n", clean)
        if not clean:
            return
        self._append_chat_bubble(sender, clean)
        if sender.lower() != "user":
            self._last_reply = clean
            is_critical_alert = (
                self._mode == "alert"
                and self._active_alert is not None
                and self._active_alert[3].lower() == "critical"
            )
            if self._mode not in _FIXED_HEIGHT_MODES and not is_critical_alert:
                preview = " ".join(clean.split())
                self.lbl_banner_badge.setStyleSheet(f"color: {self._accent_hex}; letter-spacing: 0.9px;")
                self.lbl_banner_badge.setText("◈ J.A.R.V.I.S.")
                self.lbl_banner_body.setText(preview[:165] + ("…" if len(preview) > 165 else ""))
                self.btn_banner_action.setText("Open")
                self._set_mode("speaking", auto_collapse_ms=7500)

    @pyqtSlot(str, dict, object)
    def _on_tool_card(self, tool_name: str, _args: dict, result: object) -> None:
        status = getattr(result, "status", "done")
        if not GLOBAL_AUDIO_MANAGER.is_muted:
            self.lbl_deck_state.setText(f"{tool_name.upper()} • {status.upper()}"[:22])

    @pyqtSlot(str, str, str, str)
    def _on_alert(self, category: str, title: str, message: str, severity: str) -> None:
        self._active_alert = (category, title, message, severity)
        sev_low = (severity or "info").lower()
        cat_low = (category or "").lower()
        sev_color = {"critical": "#ff0055", "warning": "#ffb700"}.get(sev_low, self._accent_hex)
        icon = {"health": "⚡", "reminder": "⏰", "proactive": "🔔"}.get(cat_low, "◈")
        self.lbl_banner_badge.setStyleSheet(f"color: {sev_color}; letter-spacing: 0.8px;")
        self.lbl_banner_badge.setText(f"{icon} {category.upper()} // {title[:26]}")
        self.lbl_banner_body.setText((message or "")[:165])
        is_real_notif = (
            (cat_low == "proactive" and title.strip().lower() != "jarvis check-in")
            or bool(_REAL_NOTIF_RE.search(title or ""))
        )
        self.btn_banner_action.setText("Read" if is_real_notif else "Open")
        if self._mode not in _FIXED_HEIGHT_MODES:
            self._set_mode("alert", auto_collapse_ms=9000 if sev_low == "critical" else 7500)

    def _on_banner_action(self) -> None:
        lbl = self.btn_banner_action.text().lower()
        if "stop" in lbl:
            if GLOBAL_DICTATION.active:
                GLOBAL_DICTATION.stop("island_button")
            self._collapse_to_compact(stop_voice=True)
        elif lbl == "read":
            self._open_inline_page("expanded")
            GLOBAL_ENGINE.process_command("read my notifications", source="island")
        else:
            self._open_inline_page("expanded")

    def _submit_command(self) -> None:
        txt = self.txt_cmd.text().strip()
        if not txt:
            return
        self.txt_cmd.clear()
        GLOBAL_ENGINE.process_command(txt, source="island")

    def _run_tool_bg(self, tool_name: str, args: dict, label: str) -> None:
        self.lbl_deck_state.setText(label)

        def _worker():
            try:
                from core.action_registry import GLOBAL_REGISTRY
                from core.llm_matrix import GLOBAL_LLM

                res = GLOBAL_REGISTRY.execute_tool(tool_name, args)
                self.sig_tool_card.emit(tool_name, args, res)
                reply = res.message or "Done!"
                GLOBAL_LLM.record_turn(f"[{label}]", reply)
                self.sig_chat_message.emit("assistant", reply)
                if not GLOBAL_AUDIO_MANAGER.is_muted:
                    GLOBAL_ENGINE.speak(reply)
            except Exception as exc:
                self.sig_chat_message.emit("assistant", f"Couldn't run {tool_name}: {exc}")
            finally:
                self.sig_status.emit("LISTENING" if GLOBAL_WAKE.is_awake else "STANDBY")

        threading.Thread(target=_worker, daemon=True).start()

    def _run_quick(self, key: str) -> None:
        first = get_first_name()
        if key == "listen":
            GLOBAL_AUDIO_MANAGER.set_muted(False)
            GLOBAL_STT.set_muted(False)
            GLOBAL_STT.set_paused(False)
            self.btn_mute.setText("🔊")
            self.btn_mute.setToolTip("Mute Mic")
            GLOBAL_WAKE.wake("island_button")
            GLOBAL_ENGINE.speak(f"I'm all ears, {first}!")
            if self._mode not in _FIXED_HEIGHT_MODES:
                self._set_mode("listening")
        elif key == "mute":
            new_mute = not GLOBAL_AUDIO_MANAGER.is_muted
            GLOBAL_AUDIO_MANAGER.set_muted(new_mute)
            GLOBAL_STT.set_muted(new_mute)
            self.btn_mute.setText("🔇" if new_mute else "🔊")
            self.btn_mute.setToolTip("Unmute Mic" if new_mute else "Mute Mic")
            if new_mute:
                self.lbl_deck_state.setText("MUTED")
                self._target_level = 0.0
                self._on_chat_message("assistant", f"Mic's muted, {first}.")
            else:
                self.lbl_deck_state.setText("LISTENING" if GLOBAL_WAKE.is_awake else "STANDBY")
                self._on_chat_message("assistant", "Mic's back on!")
        elif key == "alerts":
            GLOBAL_ENGINE.process_command("check notifications", source="island")
        elif key == "hand_gesture":
            GLOBAL_ENGINE.process_command("toggle hand gesture", source="island")
        elif key == "scan_screen":
            GLOBAL_ENGINE.process_command("what is on my screen", source="island")
        elif key == "explain_screen":
            self._run_screen_explain()
        elif key == "snip_explain":
            self._start_snip_explain("")
        elif key == "scan_camera":
            self._run_tool_bg("screen_vision", {"source": "camera"}, "CAMERA")
        elif key == "briefing":
            self._run_tool_bg("routines", {"routine_type": "morning_briefing"}, "BRIEFING")
        elif key == "diagnostics":
            GLOBAL_ENGINE.process_command("run diagnostics", source="island")
        elif key == "undo":
            def _do_undo():
                try:
                    from core.undo_system import GLOBAL_UNDO
                    ok, msg = GLOBAL_UNDO.pop_and_undo()
                except Exception as exc:
                    ok, msg = False, f"Undo failed: {exc}"
                self.sig_undo_done.emit(bool(ok), str(msg))

            threading.Thread(target=_do_undo, daemon=True).start()
        elif key in ("settings", "memory", "lab", "stats"):
            self._open_inline_page(key)
        elif key == "shortcut":
            def _do_shortcut():
                try:
                    from create_shortcut import create_desktop_shortcut
                    ok, msg = create_desktop_shortcut()
                except Exception as exc:
                    ok, msg = False, str(exc)
                self.sig_shortcut_done.emit(bool(ok), str(msg))

            threading.Thread(target=_do_shortcut, daemon=True).start()
        elif key == "focus_menu":
            self._open_focus_menu()
        elif key == "workflows_menu":
            self._open_workflows_menu()
        elif key == "web_image":
            self._prefill_or_send(
                "show me photo of ",
                "TYPE IMAGE / FORMULA",
                "Type any photo, diagram, or molecule (e.g. 'XeO2F2', 'Lamborghini') and hit Enter.",
            )
        elif key == "guide_hint":
            self._prefill_or_send(
                "show me where ",
                "GUIDE MODE READY",
                "Type any app, icon, or screen element and hit Enter so I can point it out for you.",
            )
        elif key == "dictate_toggle":
            if GLOBAL_DICTATION.active:
                total = GLOBAL_DICTATION.stop("island_button")
                self.lbl_deck_state.setText("LISTENING" if GLOBAL_WAKE.is_awake else "STANDBY")
                self._on_chat_message("assistant", f"Stopped dictation ({total} chars typed).")
            else:
                GLOBAL_AUDIO_MANAGER.set_muted(False)
                GLOBAL_STT.set_muted(False)
                GLOBAL_STT.set_paused(False)
                GLOBAL_DICTATION.start()
                GLOBAL_WAKE.wake("island_button")
                self.lbl_deck_state.setText("DICTATING")
                self._on_chat_message(
                    "assistant",
                    "Live dictation active — speak normally to type into your focused app.",
                )
        elif key == "stop_voice":
            GLOBAL_VOICE.stop()
            self.lbl_deck_state.setText("VOICE STOPPED")
            self._on_chat_message(
                "assistant",
                f"Speech stopped, {first}. Press Alt+Q anytime to interrupt me mid-sentence.",
            )

    def _quick_menu_pos(self, btn_key: str) -> QPoint:
        btn = getattr(self, "_quick_buttons", {}).get(btn_key)
        if btn is not None and btn.isVisible():
            return btn.mapToGlobal(QPoint(0, btn.height() + 4))
        return QCursor.pos()

    def _prefill_or_send(self, prefix: str, state_label: str, hint_msg: str) -> None:
        raw = self.txt_cmd.text().strip()
        if raw and not raw.lower().startswith(prefix.strip().lower()):
            self.txt_cmd.clear()
            GLOBAL_ENGINE.process_command(f"{prefix}{raw}", source="island")
            return
        self.txt_cmd.setText(prefix)
        self.txt_cmd.setFocus()
        self.txt_cmd.setCursorPosition(len(prefix))
        self.lbl_deck_state.setText(state_label)
        self._on_chat_message("assistant", hint_msg)

    def _open_focus_menu(self) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(self._menu_qss(get_current_theme()))
        if self._focus_active:
            rem = max(0, int(self._focus_remaining))
            mm, ss = divmod(rem, 60)
            hdr = menu.addAction(f"⏱ Active: {self._focus_label} ({mm:02d}:{ss:02d} left)")
            hdr.setEnabled(False)
            menu.addAction(
                "➕ Extend +10 min",
                lambda: self._run_tool_bg("focus_shield", {"action": "extend", "minutes": 10}, "FOCUS +10m"),
            )
            menu.addAction(
                "⏹ Stop Focus Shield",
                lambda: self._run_tool_bg("focus_shield", {"action": "stop"}, "FOCUS OFF"),
            )
            menu.addSeparator()

        for title, mins, lbl in (
            ("⚡ 15m Quick Sprint", 15, "Sprint"),
            ("🎯 25m Focus Shield", 25, "Focus"),
            ("📚 50m Study / Padhai", 50, "Study"),
            ("💻 90m Deep Coding", 90, "Coding"),
        ):
            menu.addAction(
                title,
                lambda _chk=False, m=mins, lb=lbl: self._run_tool_bg(
                    "focus_shield",
                    {"action": "start", "minutes": m, "label": lb},
                    f"{lb.upper()} {m}m",
                ),
            )
        menu.addSeparator()
        menu.addAction("⌨ Custom Timer...", self._prompt_custom_focus)
        menu.exec(self._quick_menu_pos("focus_menu"))

    def _prompt_custom_focus(self) -> None:
        mins, ok = QInputDialog.getInt(
            self,
            "Custom Focus Shield Timer",
            "Focus duration (minutes, 1–240):",
            30,
            1,
            240,
            5,
        )
        if ok:
            self._run_tool_bg(
                "focus_shield",
                {"action": "start", "minutes": int(mins), "label": "Focus"},
                f"FOCUS {int(mins)}m",
            )

    def _open_workflows_menu(self) -> None:
        from core.workflows import list_workflows

        menu = QMenu(self)
        menu.setStyleSheet(self._menu_qss(get_current_theme()))
        for wf in list_workflows():
            wf_name = str(wf.get("name") or "").strip()
            if not wf_name:
                continue
            step_cnt = len(wf.get("steps") or [])
            tag = "Preset" if wf_name.lower() in {"study mode", "coding mode", "gaming mode", "chill mode"} else "Custom"
            menu.addAction(
                f"▶ {wf_name} ({step_cnt} steps • {tag})",
                lambda _chk=False, n=wf_name: self._run_tool_bg(
                    "custom_workflow",
                    {"action": "run", "name": n},
                    n.upper()[:18],
                ),
            )
        menu.addSeparator()
        menu.addAction("➕ Teach New Custom Mode...", self._prefill_teach_workflow)
        menu.exec(self._quick_menu_pos("workflows_menu"))

    def _prefill_teach_workflow(self) -> None:
        template = "Whenever I say exam mode, open chrome and start 45 minute focus mode"
        self.txt_cmd.setText(template)
        self.txt_cmd.setFocus()
        self.txt_cmd.selectAll()
        self.lbl_deck_state.setText("TEACH CUSTOM MODE")
        self._on_chat_message(
            "assistant",
            "Edit this template and press Enter to save your own permanent multi-step mode!",
        )

    @pyqtSlot(bool, str)
    def _on_shortcut_done(self, ok: bool, msg: str) -> None:
        QMessageBox.information(
            self,
            "Desktop Shortcut",
            msg if ok else f"Could not create shortcut: {msg}",
        )

    @pyqtSlot(bool, str)
    def _on_undo_done(self, _ok: bool, msg: str) -> None:
        if not GLOBAL_AUDIO_MANAGER.is_muted:
            GLOBAL_ENGINE.speak(msg)
        self._on_chat_message("assistant", msg)

    # ── Instant Screen Doubt & Snip-Region Handlers ────────────────────────────
    def _run_screen_explain(self) -> None:
        if self._screen_explain_launching or self._snip_launching or self._snip_overlay is not None:
            return
        self._screen_explain_launching = True
        self._outside_timer.stop()
        self.hide()

        def _capture_bg():
            path = _capture_unique_screen_image() or ""
            self.sig_screen_captured.emit(path)

        QTimer.singleShot(180, lambda: threading.Thread(target=_capture_bg, daemon=True).start())

    @pyqtSlot(str)
    def _on_screen_explain_captured(self, path: str) -> None:
        self._screen_explain_launching = False
        self._restore_and_explain(path, "Explain what is on my screen", is_snip=False)

    @pyqtSlot(str)
    def _start_snip_explain(self, question: str = "") -> None:
        if self._snip_overlay is not None or self._snip_launching or self._screen_explain_launching:
            return
        self._snip_launching = True
        self._pre_snip_mode = self._mode
        self._pending_snip_question = (question or "").strip()
        self._outside_timer.stop()
        self.hide()

        def _launch():
            try:
                from gui.snip_overlay import SnipOverlay

                ov = SnipOverlay(accent_hex=self._accent_hex)
                self._snip_overlay = ov
                self._snip_launching = False
                ov.snip_captured.connect(self._on_snip_captured)
                ov.snip_cancelled.connect(self._on_snip_cancelled)
                ov.show()
                ov.raise_()
                ov.activateWindow()
            except Exception as exc:
                print(f"[DynamicIsland] SnipOverlay launch error: {exc}")
                self._snip_launching = False
                self._snip_overlay = None
                self._on_snip_cancelled()

        QTimer.singleShot(180, _launch)

    def _on_snip_captured(self, img_path: str) -> None:
        self._snip_overlay = None
        self._snip_launching = False
        self._pre_snip_mode = None
        q = self._pending_snip_question
        self._pending_snip_question = ""
        self._restore_and_explain(img_path, q, is_snip=True)

    def _on_snip_cancelled(self) -> None:
        self._snip_overlay = None
        self._snip_launching = False
        prev_mode = self._pre_snip_mode
        self._pre_snip_mode = None
        self._pending_snip_question = ""
        self.show()
        self.activateWindow()
        if prev_mode in _FIXED_HEIGHT_MODES and not self._outside_timer.isActive():
            self._opened_at_mono = time.monotonic()
            self._outside_timer.start()

    def _restore_and_explain(self, img_path: str, question: str, is_snip: bool) -> None:
        self.show()
        self._set_pinned(True)
        self._open_inline_page("expanded")
        if not img_path:
            self._on_chat_message("assistant", "Couldn't grab the screen just now — try again!")
            return
        tag = "snipped area" if is_snip else "screen"
        self._on_chat_message("assistant", f"Got that {tag} — checking it out for you...")
        self.lbl_deck_state.setText("ANALYZING")

        def _worker():
            try:
                from core.action_registry import GLOBAL_REGISTRY
                from core.llm_matrix import GLOBAL_LLM

                res = GLOBAL_REGISTRY.execute_tool("study_explain", {"image_path": img_path, "question": question})
                reply = res.message or "Couldn't read that cleanly, try another snip!"
                GLOBAL_LLM.record_turn(f"[Study {'Snip' if is_snip else 'Screen'} Explain]", reply)
                self.sig_chat_message.emit("assistant", reply)
                if not GLOBAL_AUDIO_MANAGER.is_muted:
                    GLOBAL_ENGINE.speak(reply)
            except Exception as exc:
                self.sig_chat_message.emit("assistant", f"Couldn't explain that capture: {exc}")
            finally:
                self.sig_status.emit("LISTENING" if GLOBAL_WAKE.is_awake else "STANDBY")

        threading.Thread(target=_worker, daemon=True).start()

    # ── Non-Blocking Keyed SafetyGate Dialog ───────────────────────────────────
    @pyqtSlot(str, str, str)
    def _show_confirm_dialog(self, title: str, details: str, request_id: str) -> None:
        req_id = request_id or uuid.uuid4().hex
        if req_id in self._confirm_dialogs:
            return
        dlg = QMessageBox(self)
        dlg.setIcon(QMessageBox.Icon.Warning)
        dlg.setWindowTitle(title)
        dlg.setTextFormat(Qt.TextFormat.PlainText)
        dlg.setText(f"{details}\n\nShould I go ahead with this, {get_first_name()}?")
        dlg.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        dlg.setDefaultButton(QMessageBox.StandardButton.No)
        dlg.setWindowModality(Qt.WindowModality.NonModal)
        dlg.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        dlg.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self._confirm_dialogs[req_id] = dlg

        def _on_finished(result_code: int, rid: str = req_id) -> None:
            self._confirm_dialogs.pop(rid, None)
            if rid in self._confirm_responded:
                self._confirm_responded.discard(rid)
                return
            self._confirm_responded.add(rid)
            GLOBAL_SAFETY_GATE.respond(result_code == QMessageBox.StandardButton.Yes, request_id=rid)
            self._confirm_responded.discard(rid)

        dlg.finished.connect(_on_finished)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    @pyqtSlot(str)
    def _hide_confirm_dialog(self, request_id: str) -> None:
        dlg = self._confirm_dialogs.pop(request_id, None)
        if dlg is not None:
            self._confirm_responded.add(request_id)
            try:
                dlg.close()
            except Exception as exc:
                print(f"[DynamicIsland] Confirm dialog close notice: {exc}")

    # ── Qt Lifecycle, Cleanup, Mouse & Paint ───────────────────────────────────
    def hideEvent(self, event) -> None:
        if hasattr(self, "_anim_timer") and self._anim_timer.isActive():
            self._anim_timer.stop()
        super().hideEvent(event)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if hasattr(self, "_anim_timer") and not self._quitting:
            self._ensure_anim_running()

    def shutdown(self) -> None:
        """Idempotent resource cleanup safe to invoke from QApplication.aboutToQuit."""
        if self._quitting:
            return
        self._quitting = True

        for timer_name in ("_anim_timer", "_info_timer", "_outside_timer", "_collapse_timer"):
            t = getattr(self, timer_name, None)
            if t is not None:
                t.stop()

        if self._snip_overlay is not None:
            try:
                self._snip_overlay.close()
            except Exception as exc:
                print(f"[DynamicIsland] Snip close notice: {exc}")
            self._snip_overlay = None

        if getattr(self, "_guide_overlay", None) is not None:
            try:
                self._guide_overlay.clear_guide()
                self._guide_overlay.close()
            except Exception as exc:
                print(f"[DynamicIsland] Guide close notice: {exc}")
            self._guide_overlay = None

        if getattr(self, "_image_popup", None) is not None:
            try:
                self._image_popup.hide_popup()
                self._image_popup.close()
            except Exception as exc:
                print(f"[DynamicIsland] Image popup close notice: {exc}")
            self._image_popup = None

        for rid, dlg in list(self._confirm_dialogs.items()):
            self._confirm_responded.add(rid)
            try:
                dlg.close()
            except Exception:
                pass
        self._confirm_dialogs.clear()

        if self._clipboard_connected:
            try:
                cb = QApplication.clipboard()
                if cb is not None:
                    cb.dataChanged.disconnect(self._on_clipboard_changed)
            except (TypeError, RuntimeError):
                pass
            self._clipboard_connected = False

        self._vol_endpoint = None
        try:
            GLOBAL_ENGINE.stop()
        except Exception as exc:
            print(f"[DynamicIsland] Engine stop notice: {exc}")
        try:
            self._tray.hide()
        except Exception as exc:
            print(f"[DynamicIsland] Tray hide notice: {exc}")

    def _quit_app(self) -> None:
        self.shutdown()
        QApplication.quit()

    def enterEvent(self, event) -> None:
        self._hovered = True
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_origin = event.globalPosition().toPoint()
            self._drag_moved = False
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            menu = QMenu(self)
            menu.setStyleSheet(self._menu_qss(get_current_theme()))
            menu.addAction(
                "⚡ Expand / Collapse",
                lambda: self._collapse_to_compact() if self._mode in _FIXED_HEIGHT_MODES else self._open_inline_page("expanded"),
            )
            menu.addAction("⚙ Settings & Customize", lambda: self._open_inline_page("settings"))
            menu.addAction("🔇 Stop Speaking (Alt+Q)", lambda: self._collapse_to_compact(stop_voice=True))
            if self._focus_active:
                menu.addAction("⏹ Stop Focus Shield", lambda: GLOBAL_ENGINE.process_command("stop focus", source="island"))
            else:
                menu.addAction("⏱ Focus Shield (25m)", lambda: GLOBAL_ENGINE.process_command("25 minute focus mode", source="island"))
            menu.addAction("🔬 Research Lab", lambda: self._open_inline_page("lab"))
            menu.addAction("📊 Live Telemetry", lambda: self._open_inline_page("stats"))
            menu.addAction("🧠 Memory", lambda: self._open_inline_page("memory"))
            menu.addAction("📌 Create Desktop Shortcut", lambda: self._run_quick("shortcut"))
            menu.addSeparator()
            menu.addAction("↺ Snap Top-Center", self._snap_center)
            menu.addAction("⏻ Quit JARVIS", self._quit_app)
            menu.exec(event.globalPosition().toPoint())

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if event.buttons() == Qt.MouseButton.LeftButton and self._drag_origin is not None:
            delta = event.globalPosition().toPoint() - self._drag_origin
            if abs(delta.x()) > 4 or abs(delta.y()) > 4:
                self._drag_moved = True
                self._user_offset_x += delta.x()
                self._user_offset_y += delta.y()
                self._drag_origin = event.globalPosition().toPoint()
                self._reposition()
                event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and not self._drag_moved:
            if self._mode in ("compact", "listening", "thinking", "speaking", "alert", "hud_pill"):
                self._open_inline_page("expanded")
        self._drag_origin = None
        self._drag_moved = False

    def _snap_center(self) -> None:
        screen = QApplication.screenAt(self.frameGeometry().center()) or QApplication.primaryScreen()
        primary = QApplication.primaryScreen()
        if screen and primary:
            s_geo = screen.availableGeometry()
            p_geo = primary.availableGeometry()
            self._user_offset_x = (s_geo.left() + (s_geo.width() - self.width()) // 2) - (
                p_geo.left() + (p_geo.width() - self.width()) // 2
            )
            self._user_offset_y = (s_geo.top() + self._top_margin) - (p_geo.top() + self._top_margin)
        else:
            self._user_offset_x = 0
            self._user_offset_y = 0
        self._reposition()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(1.2, 1.2, float(self.width()) - 2.4, float(self.height()) - 2.4)
        rad = min(self._cur_r, rect.height() / 2.0)
        path = QPainterPath()
        path.addRoundedRect(rect, rad, rad)

        r, g, b = self._bg_rgb
        alpha = int(round(self._opacity * 255))
        painter.fillPath(path, QBrush(QColor(r, g, b, max(100, min(255, alpha)))))

        border_hex = self._accent_hex
        if self._mode == "alert" and self._active_alert:
            sev = self._active_alert[3].lower()
            border_hex = {"critical": "#ff0055", "warning": "#ffb700"}.get(sev, self._accent_hex)

        if self._border_glow:
            b_col = parse_color(border_hex, self._accent_hex)
            b_alpha = 225 if self._mode != "compact" else int(125 + 55 * math.sin(self._phase * 2.0))
            b_col.setAlpha(max(80, min(255, b_alpha)))
            painter.setPen(QPen(b_col, 1.4 if self._mode != "compact" else 1.15))
            painter.drawPath(path)
        else:
            painter.setPen(QPen(QColor(255, 255, 255, 45), 1.0))
            painter.drawPath(path)
