"""
JARVIS AI - Dynamic Island Edition
A lightweight, morphing obsidian glass Dynamic Island for Windows containing EVERY original
JARVIS feature inline (Chat, Deep Research Lab, Live Telemetry, Neural Memory, full Settings,
10 Live Themes, Transparency, First-Run Setup, Desktop Shortcut & Live Windows Pills).

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# =========================================================================================
"""

from __future__ import annotations

import math
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PyQt6.QtCore import QPoint, QRectF, Qt, QTimer, pyqtSignal, pyqtSlot
from PyQt6.QtGui import (
    QBrush, QColor, QCursor, QFont, QIcon, QMouseEvent, QPainter, QPainterPath, QPen, QRadialGradient
)
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QMenu, QMessageBox, QProgressBar, QPushButton,
    QScrollArea, QSlider, QStackedWidget, QSystemTrayIcon, QTextEdit,
    QVBoxLayout, QWidget
)

try:
    import psutil
    HAVE_PSUTIL = True
except ImportError:
    HAVE_PSUTIL = False

from config import get_first_name, load_config, save_config, update_section
from core.audio_manager import GLOBAL_AUDIO_MANAGER
from core.engine import GLOBAL_ENGINE
from core.memory_matrix import GLOBAL_MEMORY
from core.safety_gate import GLOBAL_SAFETY_GATE
from core.stt_engine import GLOBAL_STT
from core.voice_engine import GLOBAL_VOICE
from core.wake_word import GLOBAL_WAKE
from gui.theme_engine import THEMES, get_current_theme, set_active_theme

_REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"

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
    "expanded": (568.0, 358.0, 26.0),
    "settings": (576.0, 520.0, 26.0),
    "memory": (548.0, 370.0, 26.0),
    "setup": (548.0, 456.0, 26.0),
    "lab": (576.0, 410.0, 26.0),
    "stats": (548.0, 340.0, 26.0),
}

_FIXED_HEIGHT_MODES = {"settings", "memory", "setup", "lab", "stats", "expanded"}


def _hex_to_rgb(hex_color: str, fallback: Tuple[int, int, int] = (5, 9, 14)) -> Tuple[int, int, int]:
    h = (hex_color or "").lstrip("#")
    if len(h) == 6:
        try:
            return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        except Exception:
            pass
    return fallback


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

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        cy = h / 2.0
        accent = QColor(self.accent_hex)

        if self.mode == "hud_pill":
            painter.setFont(QFont("Segoe UI Emoji", 12))
            painter.setPen(QColor("#ffffff"))
            painter.drawText(QRectF(14.0, 0.0, 28.0, h), Qt.AlignmentFlag.AlignCenter, self.pill_icon)

            if self.pill_progress is not None:
                painter.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
                painter.setPen(QColor("#eaf7fa"))
                painter.drawText(QRectF(44.0, 0.0, 96.0, h), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.pill_label)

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
                painter.drawText(QRectF(44.0, 0.0, w - 58.0, h), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.pill_label)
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
            painter.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
            painter.setPen(QColor("#eaf8fc"))
            painter.drawText(QRectF(42.0, 0.0, 74.0, h), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "JARVIS")
            if self.show_waveform:
                self._draw_bars(painter, start_x=max(96.0, w * 0.49), cy=cy, count=5, max_h=12.0, active=False, accent=accent)
            if self.show_clock:
                painter.setFont(QFont("Consolas", 9))
                painter.setPen(QColor("#92b8c7"))
                painter.drawText(QRectF(w - 58.0, 0.0, 44.0, h), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, self.clock_text)
        elif self.mode == "listening":
            painter.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
            painter.setPen(accent)
            painter.drawText(QRectF(42.0, 0.0, 96.0, h), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "LISTENING")
            bar_count = max(10, int((w - 156.0) / 5.5))
            self._draw_bars(painter, start_x=138.0, cy=cy, count=bar_count, max_h=24.0, active=True, accent=accent)
        elif self.mode == "thinking":
            painter.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
            painter.setPen(QColor("#e8f8fc"))
            dots = "." * (int(self.phase * 2.5) % 4)
            painter.drawText(QRectF(42.0, 0.0, 145.0, h), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, f"Thinking{dots}")
            bar_count = max(6, int((w - 196.0) / 5.5))
            self._draw_bars(painter, start_x=180.0, cy=cy, count=bar_count, max_h=16.0, active=True, accent=accent)

    def _draw_bars(self, painter: QPainter, start_x: float, cy: float, count: int, max_h: float, active: bool, accent: QColor) -> None:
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
    """Complete original JARVIS packed cleanly inside one morphing obsidian Dynamic Island."""

    sig_audio_level = pyqtSignal(float)
    sig_status = pyqtSignal(str)
    sig_chat_message = pyqtSignal(str, str)
    sig_tool_card = pyqtSignal(str, dict, object)
    sig_alert = pyqtSignal(str, str, str, str)
    sig_confirm_request = pyqtSignal(str, str)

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
        self._top_margin = int(isl_cfg.get("top_margin", 10))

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
        self._audio_level = 0.0
        self._target_level = 0.0
        self._status_text = "STANDBY"
        self._last_reply = f"Hey {get_first_name()}! Tap me or say 'Hey Jarvis' anytime."
        self._chat_turns: List[Tuple[str, str]] = [("assistant", self._last_reply)]
        self._active_alert: Optional[Tuple[str, str, str, str]] = None
        self._hovered = False

        # Sensor baselines
        self._last_vol_pct: Optional[int] = None
        self._last_vol_muted: Optional[bool] = None
        self._vol_endpoint = None
        self._last_bat_plugged: Optional[bool] = None
        self._last_bat_low_alert = False
        self._last_clip_text = ""

        self._collapse_timer = QTimer(self)
        self._collapse_timer.setSingleShot(True)
        self._collapse_timer.timeout.connect(self._auto_collapse)

        self._build_overlays()
        self._init_tray()
        self._connect_signals()

        self.resize(int(self._cur_w), int(self._cur_h))
        self._reposition()
        self._sync_overlay_visibility()

        # Click-outside-to-collapse watcher (runs only while Island is expanded)
        self._outside_was_down = False
        self._opened_at_mono = 0.0
        self._outside_timer = QTimer(self)
        self._outside_timer.setInterval(55)
        self._outside_timer.timeout.connect(self._check_outside_click)

        if not bool(isl_cfg.get("setup_completed", False)):
            self._open_inline_page("setup")

        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._tick)
        self._anim_timer.start(16)

        self._info_timer = QTimer(self)
        self._info_timer.timeout.connect(self._refresh_sensors_and_clock)
        self._info_timer.start(1000)

    # =========================================================================================
    # >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
    # =========================================================================================

    def _target_dims(self, mode: str) -> Tuple[float, float, float]:
        bw, bh, br = _BASE_GEOMETRY.get(mode, _BASE_GEOMETRY["compact"])
        if mode in _FIXED_HEIGHT_MODES:
            return bw, bh, br
        sc = _SIZE_SCALES.get(self._size_preset, 1.0)
        return bw * sc, bh * sc, br

    def _scroll_qss(self) -> str:
        return (
            "QScrollArea { background: transparent; border: none; }"
            "QScrollBar:vertical { background: transparent; width: 6px; margin: 2px 0; }"
            f"QScrollBar::handle:vertical {{ background: {self._accent_hex}; min-height: 22px; border-radius: 3px; }}"
            "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }"
            "QScrollBar:horizontal { height: 0px; }"
        )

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
        self.lbl_banner_badge = QLabel("◈ J.A.R.V.I.S.")
        self.lbl_banner_badge.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        self.lbl_banner_badge.setStyleSheet(f"color: {self._accent_hex}; letter-spacing: 0.8px;")
        b_top.addWidget(self.lbl_banner_badge)
        b_top.addStretch()

        self.btn_banner_action = QPushButton("Open")
        self.btn_banner_action.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_banner_action.setStyleSheet(self._pill_btn_qss(highlight=True))
        self.btn_banner_action.clicked.connect(self._on_banner_action)
        b_top.addWidget(self.btn_banner_action)

        btn_bclose = QPushButton("×")
        btn_bclose.setFixedSize(20, 20)
        btn_bclose.setStyleSheet(self._micro_icon_qss())
        btn_bclose.clicked.connect(self._collapse_to_compact)
        b_top.addWidget(btn_bclose)
        b_lay.addLayout(b_top)

        self.lbl_banner_body = QLabel("")
        self.lbl_banner_body.setWordWrap(True)
        self.lbl_banner_body.setFont(QFont("Segoe UI", 9))
        self.lbl_banner_body.setStyleSheet("color: #eaf7fa;")
        b_lay.addWidget(self.lbl_banner_body, stretch=1)

        # Inline multi-page stack (ZERO separate windows!)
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

        # Header
        dh = QHBoxLayout()
        dh.setSpacing(8)
        self.lbl_deck_title = QLabel("◈ J.A.R.V.I.S.")
        self.lbl_deck_title.setFont(QFont("Consolas", 10, QFont.Weight.Bold))
        self.lbl_deck_title.setStyleSheet(f"color: {self._accent_hex}; letter-spacing: 1px;")
        dh.addWidget(self.lbl_deck_title)

        self.lbl_deck_state = QLabel("STANDBY")
        self.lbl_deck_state.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        self.lbl_deck_state.setStyleSheet("color: #00ff88; background: rgba(0,255,136,0.12); border-radius: 8px; padding: 2px 7px;")
        dh.addWidget(self.lbl_deck_state)
        dh.addStretch()

        self.lbl_deck_telem = QLabel("CPU --% • RAM --%")
        self.lbl_deck_telem.setFont(QFont("Consolas", 8))
        self.lbl_deck_telem.setStyleSheet("color: #96bccb;")
        dh.addWidget(self.lbl_deck_telem)

        btn_collapse = QPushButton("−")
        btn_collapse.setFixedSize(22, 22)
        btn_collapse.setToolTip("Collapse Island")
        btn_collapse.setStyleSheet(self._micro_icon_qss())
        btn_collapse.clicked.connect(self._collapse_to_compact)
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

        # Scrollable multi-turn chat terminal right inside the Island
        self._chat_scroll = QScrollArea()
        self._chat_scroll.setWidgetResizable(True)
        self._chat_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._chat_scroll.setStyleSheet(
            "QScrollArea { background: rgba(255,255,255,0.045); border: 1px solid rgba(255,255,255,0.09); border-radius: 12px; }"
            + self._scroll_qss()
        )
        self._chat_box = QWidget()
        self._chat_lay = QVBoxLayout(self._chat_box)
        self._chat_lay.setContentsMargins(10, 8, 10, 8)
        self._chat_lay.setSpacing(6)
        self._chat_lay.addStretch()
        self._chat_scroll.setWidget(self._chat_box)
        self._append_chat_bubble("assistant", self._last_reply)
        d_lay.addWidget(self._chat_scroll, stretch=1)

        # Command bar
        cmd_row = QHBoxLayout()
        cmd_row.setSpacing(6)
        self.txt_cmd = QLineEdit()
        self.txt_cmd.setPlaceholderText("Ask Jarvis anything, check alerts, or run a command...")
        self.txt_cmd.setStyleSheet(self._input_qss())
        self.txt_cmd.returnPressed.connect(self._submit_command)
        cmd_row.addWidget(self.txt_cmd, stretch=1)

        btn_send = QPushButton("➤")
        btn_send.setFixedSize(34, 30)
        btn_send.setStyleSheet(self._pill_btn_qss(highlight=True))
        btn_send.clicked.connect(self._submit_command)
        cmd_row.addWidget(btn_send)

        btn_mic = QPushButton("🎤")
        btn_mic.setFixedSize(34, 30)
        btn_mic.setToolTip("Listen Now")
        btn_mic.setStyleSheet(self._pill_btn_qss())
        btn_mic.clicked.connect(lambda: self._run_quick("listen"))
        cmd_row.addWidget(btn_mic)

        self.btn_mute = QPushButton("🔇")
        self.btn_mute.setFixedSize(34, 30)
        self.btn_mute.setToolTip("Toggle Mute")
        self.btn_mute.setStyleSheet(self._pill_btn_qss())
        self.btn_mute.clicked.connect(lambda: self._run_quick("mute"))
        cmd_row.addWidget(self.btn_mute)
        d_lay.addLayout(cmd_row)

        # Complete feature grid (all 12 core JARVIS features cleanly labeled, zero cutoff!)
        grid = QGridLayout()
        grid.setSpacing(5)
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
        ]
        for label, act_key, r, c in quick_items:
            b = QPushButton(label)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(self._pill_btn_qss())
            b.clicked.connect(lambda _ch=False, k=act_key: self._run_quick(k))
            grid.addWidget(b, r, c)
        d_lay.addLayout(grid)

        lbl_attr = QLabel("JARVIS AI Dynamic Island • Made by Soumya shrichandani")
        lbl_attr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_attr.setFont(QFont("Consolas", 7))
        lbl_attr.setStyleSheet("color: rgba(180, 210, 222, 0.55);")
        d_lay.addWidget(lbl_attr)
        return page

    def _build_page_settings(self) -> QWidget:
        """Complete inline Settings & Customizer with ZERO horizontal overflow."""
        page = QWidget()
        root = QVBoxLayout(page)
        root.setContentsMargins(16, 12, 16, 12)
        root.setSpacing(8)

        hdr = QHBoxLayout()
        btn_back = QPushButton("← Back")
        btn_back.setStyleSheet(self._pill_btn_qss())
        btn_back.clicked.connect(lambda: self._open_inline_page("expanded"))
        hdr.addWidget(btn_back)

        lbl_t = QLabel("⚙ SETTINGS & CUSTOMIZE")
        lbl_t.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        lbl_t.setStyleSheet(f"color: {self._accent_hex};")
        hdr.addWidget(lbl_t)
        hdr.addStretch()

        btn_save = QPushButton("💾 Save")
        btn_save.setStyleSheet(self._pill_btn_qss(highlight=True))
        btn_save.clicked.connect(self._save_inline_settings)
        hdr.addWidget(btn_save)
        root.addLayout(hdr)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet(self._scroll_qss())

        body = QWidget()
        lay = QGridLayout(body)
        lay.setContentsMargins(2, 2, 10, 4)
        lay.setVerticalSpacing(7)
        lay.setHorizontalSpacing(10)
        lay.setColumnStretch(0, 0)
        lay.setColumnStretch(1, 1)

        cfg = load_config()
        r = 0

        # Theme picker + swatches
        lay.addWidget(self._small_lbl("Theme (10):"), r, 0)
        self.combo_theme = QComboBox()
        self.combo_theme.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.combo_theme.setMinimumContentsLength(18)
        for k, v in THEMES.items():
            self.combo_theme.addItem(v["name"], k)
        ti = self.combo_theme.findData(self._theme_key)
        if ti >= 0:
            self.combo_theme.setCurrentIndex(ti)
        self.combo_theme.setStyleSheet(self._combo_qss())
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
            sw.setStyleSheet(f"QPushButton {{ background: {v['primary']}; border: 1.5px solid rgba(255,255,255,0.65); border-radius: 10px; }}")
            sw.clicked.connect(lambda _c=False, tk=k: self._pick_theme_key(tk))
            sw_row.addWidget(sw)
        sw_row.addStretch()
        lay.addLayout(sw_row, r, 0, 1, 2)
        r += 1

        self.lbl_op_val = self._small_lbl(f"Transparency ({int(self._opacity * 100)}%):")
        lay.addWidget(self.lbl_op_val, r, 0)
        self.slider_opacity = QSlider(Qt.Orientation.Horizontal)
        self.slider_opacity.setRange(45, 100)
        self.slider_opacity.setValue(int(self._opacity * 100))
        self.slider_opacity.valueChanged.connect(self._preview_opacity_live)
        lay.addWidget(self.slider_opacity, r, 1)
        r += 1

        lay.addWidget(self._small_lbl("Island Size:"), r, 0)
        self.combo_size = QComboBox()
        self.combo_size.addItems(["compact", "normal", "wide"])
        self.combo_size.setCurrentText(self._size_preset)
        self.combo_size.setStyleSheet(self._combo_qss())
        lay.addWidget(self.combo_size, r, 1)
        r += 1

        self.lbl_margin_val = self._small_lbl(f"Top Offset ({self._top_margin}px):")
        lay.addWidget(self.lbl_margin_val, r, 0)
        self.slider_margin = QSlider(Qt.Orientation.Horizontal)
        self.slider_margin.setRange(0, 40)
        self.slider_margin.setValue(self._top_margin)
        self.slider_margin.valueChanged.connect(self._preview_margin_live)
        lay.addWidget(self.slider_margin, r, 1)
        r += 1

        lay.addWidget(self._small_lbl("Your Name:"), r, 0)
        self.txt_set_name = QLineEdit(str(cfg.get("system", {}).get("user_name", "")))
        self.txt_set_name.setStyleSheet(self._input_qss())
        lay.addWidget(self.txt_set_name, r, 1)
        r += 1

        lay.addWidget(self._small_lbl("TTS Engine:"), r, 0)
        self.combo_set_tts = QComboBox()
        self.combo_set_tts.addItems(["edgetts", "pyttsx3"])
        self.combo_set_tts.setCurrentText(cfg.get("voice", {}).get("tts_provider", "edgetts"))
        self.combo_set_tts.setStyleSheet(self._combo_qss())
        lay.addWidget(self.combo_set_tts, r, 1)
        r += 1

        lay.addWidget(self._small_lbl("Buddy Voice:"), r, 0)
        v_row = QHBoxLayout()
        v_row.setSpacing(6)
        self.combo_set_voice = QComboBox()
        self.combo_set_voice.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.combo_set_voice.setMinimumContentsLength(16)
        cur_v = cfg.get("voice", {}).get("edge_voice", "en-US-AndrewNeural")
        for label, val in GLOBAL_VOICE.get_available_voices():
            self.combo_set_voice.addItem(label, val)
            if val == cur_v:
                self.combo_set_voice.setCurrentText(label)
        self.combo_set_voice.setStyleSheet(self._combo_qss())
        v_row.addWidget(self.combo_set_voice, stretch=1)
        btn_tv = QPushButton("🔊")
        btn_tv.setFixedSize(30, 26)
        btn_tv.setToolTip("Test Voice")
        btn_tv.setStyleSheet(self._pill_btn_qss())
        btn_tv.clicked.connect(lambda: self._test_selected_voice(self.combo_set_voice, self.txt_set_name))
        v_row.addWidget(btn_tv)
        lay.addLayout(v_row, r, 1)
        r += 1

        lay.addWidget(self._small_lbl("LLM Provider:"), r, 0)
        self.combo_set_llm = QComboBox()
        self.combo_set_llm.addItems(["gemini", "openai", "groq", "deepseek", "ollama", "lm_studio"])
        self.combo_set_llm.setCurrentText(cfg.get("providers", {}).get("llm_provider", "gemini"))
        self.combo_set_llm.setStyleSheet(self._combo_qss())
        lay.addWidget(self.combo_set_llm, r, 1)
        r += 1

        lay.addWidget(self._small_lbl("Gemini Key:"), r, 0)
        self.txt_set_gemini = QLineEdit(str(cfg.get("providers", {}).get("gemini_api_key", "")))
        self.txt_set_gemini.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_set_gemini.setPlaceholderText("Stored locally only")
        self.txt_set_gemini.setStyleSheet(self._input_qss())
        lay.addWidget(self.txt_set_gemini, r, 1)
        r += 1

        lay.addWidget(self._small_lbl("OpenAI/Groq Key:"), r, 0)
        self.txt_set_altkey = QLineEdit(
            str(cfg.get("providers", {}).get("openai_api_key", "") or cfg.get("providers", {}).get("groq_api_key", ""))
        )
        self.txt_set_altkey.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_set_altkey.setPlaceholderText("Optional alternate provider key")
        self.txt_set_altkey.setStyleSheet(self._input_qss())
        lay.addWidget(self.txt_set_altkey, r, 1)
        r += 1

        n_cfg = cfg.get("notifications", {})
        lay.addWidget(self._small_lbl("Ignored Apps:"), r, 0)
        self.txt_set_ignored = QLineEdit(", ".join(n_cfg.get("ignored_apps", ["Windows System", "NVIDIA", "Realtek", "Settings"])))
        self.txt_set_ignored.setStyleSheet(self._input_qss())
        lay.addWidget(self.txt_set_ignored, r, 1)
        r += 1

        # Feature toggles
        self.chk_glow = self._make_chk("Glowing border", self._border_glow)
        self.chk_clock = self._make_chk("Show clock in pill", self._show_clock)
        self.chk_wave = self._make_chk("Show mini waveform", self._show_waveform)
        self.chk_vol = self._make_chk("Volume change pill", self._detect_volume)
        self.chk_bat = self._make_chk("Battery / charger pill", self._detect_battery)
        self.chk_clip = self._make_chk("Clipboard copy pill", self._detect_clipboard)
        self.chk_n_start = self._make_chk("Startup popup summary", bool(n_cfg.get("announce_on_startup", True)))
        self.chk_n_toast = self._make_chk("Live notification pills", bool(n_cfg.get("live_toast_alerts", True)))
        self.chk_n_voice = self._make_chk("Speak new popups aloud", bool(n_cfg.get("live_voice_alerts", False)))
        self.chk_n_otp = self._make_chk("Hide OTPs aloud", bool(n_cfg.get("privacy_hide_otp", True)))
        self.chk_n_conf = self._make_chk("Confirm before reply", bool(n_cfg.get("confirm_before_reply", True)))

        toggles = [
            self.chk_glow, self.chk_clock, self.chk_wave, self.chk_vol,
            self.chk_bat, self.chk_clip, self.chk_n_start, self.chk_n_toast,
            self.chk_n_voice, self.chk_n_otp, self.chk_n_conf,
        ]
        for idx, chk in enumerate(toggles):
            lay.addWidget(chk, r + (idx // 2), idx % 2)
        r += (len(toggles) + 1) // 2

        scroll.setWidget(body)
        root.addWidget(scroll, stretch=1)

        # Clear bottom shortcut & setup row inside Settings
        foot = QHBoxLayout()
        foot.setSpacing(8)
        btn_shortcut = QPushButton("📌 Create Desktop Shortcut")
        btn_shortcut.setStyleSheet(self._pill_btn_qss(highlight=True))
        btn_shortcut.clicked.connect(lambda: self._run_quick("shortcut"))
        foot.addWidget(btn_shortcut)

        btn_setup = QPushButton("🧙 Run Setup Again")
        btn_setup.setStyleSheet(self._pill_btn_qss())
        btn_setup.clicked.connect(lambda: self._open_inline_page("setup"))
        foot.addWidget(btn_setup)
        foot.addStretch()
        root.addLayout(foot)
        return page

    def _build_page_memory(self) -> QWidget:
        """Inline Neural Memory viewer with Add & Delete."""
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(8)

        hdr = QHBoxLayout()
        btn_back = QPushButton("← Back")
        btn_back.setStyleSheet(self._pill_btn_qss())
        btn_back.clicked.connect(lambda: self._open_inline_page("expanded"))
        hdr.addWidget(btn_back)
        lbl = QLabel("🧠 NEURAL MEMORY")
        lbl.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        lbl.setStyleSheet(f"color: {self._accent_hex};")
        hdr.addWidget(lbl)
        hdr.addStretch()
        lay.addLayout(hdr)

        add_row = QHBoxLayout()
        self.txt_mem_add = QLineEdit()
        self.txt_mem_add.setPlaceholderText("Add something for Jarvis to remember...")
        self.txt_mem_add.setStyleSheet(self._input_qss())
        self.txt_mem_add.returnPressed.connect(self._add_memory_fact)
        add_row.addWidget(self.txt_mem_add, stretch=1)
        btn_add = QPushButton("+ Add")
        btn_add.setStyleSheet(self._pill_btn_qss(highlight=True))
        btn_add.clicked.connect(self._add_memory_fact)
        add_row.addWidget(btn_add)
        lay.addLayout(add_row)

        self._mem_scroll = QScrollArea()
        self._mem_scroll.setWidgetResizable(True)
        self._mem_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._mem_scroll.setStyleSheet(self._scroll_qss())
        self._mem_container = QWidget()
        self._mem_list_lay = QVBoxLayout(self._mem_container)
        self._mem_list_lay.setSpacing(5)
        self._mem_list_lay.setContentsMargins(0, 0, 4, 0)
        self._mem_scroll.setWidget(self._mem_container)
        lay.addWidget(self._mem_scroll, stretch=1)
        return page

    def _build_page_setup(self) -> QWidget:
        """Sleek first-ever inline setup inside the Dynamic Island."""
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(20, 15, 20, 14)
        lay.setSpacing(9)

        t = QLabel("◈ WELCOME TO JARVIS DYNAMIC ISLAND")
        t.setFont(QFont("Consolas", 10, QFont.Weight.Bold))
        t.setStyleSheet(f"color: {self._accent_hex}; letter-spacing: 0.8px;")
        lay.addWidget(t)

        sub = QLabel("Quick 15-second setup — pick your name, theme, transparency & voice. Zero heavy windows!")
        sub.setWordWrap(True)
        sub.setStyleSheet("color: #a9ccd8; font-size: 11px;")
        lay.addWidget(sub)

        grid = QGridLayout()
        grid.setVerticalSpacing(8)
        grid.setHorizontalSpacing(10)
        grid.setColumnStretch(1, 1)
        cfg = load_config()

        grid.addWidget(self._small_lbl("Your Name:"), 0, 0)
        self.txt_su_name = QLineEdit(str(cfg.get("system", {}).get("user_name", "")))
        self.txt_su_name.setPlaceholderText("What should I call you?")
        self.txt_su_name.setStyleSheet(self._input_qss())
        grid.addWidget(self.txt_su_name, 0, 1)

        grid.addWidget(self._small_lbl("Pick Theme:"), 1, 0)
        self.combo_su_theme = QComboBox()
        self.combo_su_theme.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.combo_su_theme.setMinimumContentsLength(16)
        for k, v in THEMES.items():
            self.combo_su_theme.addItem(v["name"], k)
        ti = self.combo_su_theme.findData(self._theme_key)
        if ti >= 0:
            self.combo_su_theme.setCurrentIndex(ti)
        self.combo_su_theme.setStyleSheet(self._combo_qss())
        self.combo_su_theme.currentIndexChanged.connect(lambda: self._pick_theme_key(str(self.combo_su_theme.currentData())))
        grid.addWidget(self.combo_su_theme, 1, 1)

        grid.addWidget(self._small_lbl("Transparency:"), 2, 0)
        self.slider_su_op = QSlider(Qt.Orientation.Horizontal)
        self.slider_su_op.setRange(45, 100)
        self.slider_su_op.setValue(int(self._opacity * 100))
        self.slider_su_op.valueChanged.connect(self._preview_opacity_live)
        grid.addWidget(self.slider_su_op, 2, 1)

        grid.addWidget(self._small_lbl("Buddy Voice:"), 3, 0)
        vr = QHBoxLayout()
        self.combo_su_voice = QComboBox()
        self.combo_su_voice.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.combo_su_voice.setMinimumContentsLength(16)
        for label, val in GLOBAL_VOICE.get_available_voices()[:7]:
            self.combo_su_voice.addItem(label, val)
        self.combo_su_voice.setStyleSheet(self._combo_qss())
        vr.addWidget(self.combo_su_voice, stretch=1)
        bt = QPushButton("🔊")
        bt.setFixedSize(30, 26)
        bt.setStyleSheet(self._pill_btn_qss())
        bt.clicked.connect(lambda: self._test_selected_voice(self.combo_su_voice, self.txt_su_name))
        vr.addWidget(bt)
        grid.addLayout(vr, 3, 1)

        grid.addWidget(self._small_lbl("Gemini Key (opt):"), 4, 0)
        self.txt_su_key = QLineEdit(str(cfg.get("providers", {}).get("gemini_api_key", "")))
        self.txt_su_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_su_key.setPlaceholderText("Optional — offline commands work without a key")
        self.txt_su_key.setStyleSheet(self._input_qss())
        grid.addWidget(self.txt_su_key, 4, 1)

        self.chk_su_shortcut = self._make_chk("📌 Create Desktop Shortcut so JARVIS launches with 1 click", False)
        grid.addWidget(self.chk_su_shortcut, 5, 0, 1, 2)

        lay.addLayout(grid)
        lay.addStretch()

        row_btn = QHBoxLayout()
        btn_skip = QPushButton("Skip for now")
        btn_skip.setStyleSheet(self._pill_btn_qss())
        btn_skip.clicked.connect(lambda: self._finish_setup(save_fields=False))
        row_btn.addWidget(btn_skip)
        row_btn.addStretch()
        btn_go = QPushButton("🚀 Launch Dynamic Island")
        btn_go.setStyleSheet(self._pill_btn_qss(highlight=True))
        btn_go.clicked.connect(lambda: self._finish_setup(save_fields=True))
        row_btn.addWidget(btn_go)
        lay.addLayout(row_btn)
        return page

    def _build_page_lab(self) -> QWidget:
        """Inline Deep Research Lab inside the Dynamic Island."""
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(8)

        hdr = QHBoxLayout()
        btn_back = QPushButton("← Back")
        btn_back.setStyleSheet(self._pill_btn_qss())
        btn_back.clicked.connect(lambda: self._open_inline_page("expanded"))
        hdr.addWidget(btn_back)
        lbl = QLabel("🔬 RESEARCH LAB")
        lbl.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        lbl.setStyleSheet(f"color: {self._accent_hex};")
        hdr.addWidget(lbl)
        hdr.addStretch()
        btn_ref = QPushButton("↻ Refresh")
        btn_ref.setStyleSheet(self._pill_btn_qss())
        btn_ref.clicked.connect(self._reload_reports_list)
        hdr.addWidget(btn_ref)
        lay.addLayout(hdr)

        row = QHBoxLayout()
        self.txt_lab_topic = QLineEdit()
        self.txt_lab_topic.setPlaceholderText("Enter a topic for deep research report...")
        self.txt_lab_topic.setStyleSheet(self._input_qss())
        self.txt_lab_topic.returnPressed.connect(self._run_research)
        row.addWidget(self.txt_lab_topic, stretch=1)
        btn_run = QPushButton("🔬 Research")
        btn_run.setStyleSheet(self._pill_btn_qss(highlight=True))
        btn_run.clicked.connect(self._run_research)
        row.addWidget(btn_run)
        lay.addLayout(row)

        self.combo_reports = QComboBox()
        self.combo_reports.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.combo_reports.setMinimumContentsLength(20)
        self.combo_reports.setStyleSheet(self._combo_qss())
        self.combo_reports.currentIndexChanged.connect(self._open_selected_report)
        lay.addWidget(self.combo_reports)

        self.txt_lab_view = QTextEdit()
        self.txt_lab_view.setReadOnly(True)
        self.txt_lab_view.setPlaceholderText("Saved Markdown reports appear here...")
        self.txt_lab_view.setStyleSheet(
            "QTextEdit { background: rgba(255,255,255,0.045); color: #e8f7fa; border: 1px solid rgba(255,255,255,0.10); border-radius: 10px; padding: 8px; font-size: 10px; }"
            + self._scroll_qss()
        )
        lay.addWidget(self.txt_lab_view, stretch=1)
        return page

    def _build_page_stats(self) -> QWidget:
        """Inline Live Hardware Telemetry gauges inside the Dynamic Island."""
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(18, 12, 18, 14)
        lay.setSpacing(10)

        hdr = QHBoxLayout()
        btn_back = QPushButton("← Back")
        btn_back.setStyleSheet(self._pill_btn_qss())
        btn_back.clicked.connect(lambda: self._open_inline_page("expanded"))
        hdr.addWidget(btn_back)
        lbl = QLabel("📊 LIVE TELEMETRY")
        lbl.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        lbl.setStyleSheet(f"color: {self._accent_hex};")
        hdr.addWidget(lbl)
        hdr.addStretch()
        btn_diag = QPushButton("⚡ Full Diag")
        btn_diag.setStyleSheet(self._pill_btn_qss(highlight=True))
        btn_diag.clicked.connect(lambda: (self._open_inline_page("expanded"), self._run_quick("diagnostics")))
        hdr.addWidget(btn_diag)
        lay.addLayout(hdr)

        bar_qss = (
            "QProgressBar { background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.12); "
            "border-radius: 7px; height: 18px; text-align: center; color: #f0fbff; font-size: 10px; font-weight: bold; }"
            f"QProgressBar::chunk {{ background: {self._accent_hex}; border-radius: 6px; }}"
        )
        self._stat_bars: Dict[str, QProgressBar] = {}
        self._stat_meta: Dict[str, QLabel] = {}
        for key, title in [("cpu", "CPU Load"), ("ram", "Memory (RAM)"), ("disk", "Disk (C:)"), ("bat", "Battery")]:
            row = QHBoxLayout()
            row.addWidget(self._small_lbl(title))
            row.addStretch()
            meta = QLabel("--")
            meta.setStyleSheet("color: #9ec4d1; font-size: 10px;")
            row.addWidget(meta)
            lay.addLayout(row)

            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setStyleSheet(bar_qss)
            lay.addWidget(bar)
            self._stat_bars[key] = bar
            self._stat_meta[key] = meta

        lay.addStretch()
        return page

    # ── Styles ─────────────────────────────────────────────────────────────────
    @staticmethod
    def _small_lbl(text: str) -> QLabel:
        l = QLabel(text)
        l.setStyleSheet("color: #cce5ee; font-size: 11px;")
        return l

    @staticmethod
    def _make_chk(text: str, checked: bool) -> QCheckBox:
        c = QCheckBox(text)
        c.setChecked(checked)
        c.setStyleSheet("QCheckBox { color: #d8eef5; font-size: 10px; spacing: 6px; }")
        return c

    @staticmethod
    def _input_qss() -> str:
        return (
            "QLineEdit { background: rgba(255,255,255,0.075); color: #f0fbff; border: 1px solid rgba(255,255,255,0.20); "
            "border-radius: 12px; padding: 6px 11px; font-size: 11px; } "
            "QLineEdit:focus { border: 1px solid #00f3ff; background: rgba(255,255,255,0.11); }"
        )

    @staticmethod
    def _combo_qss() -> str:
        return (
            "QComboBox { background: rgba(12,20,28,0.88); color: #f0fbff; border: 1px solid rgba(255,255,255,0.20); "
            "border-radius: 10px; padding: 4px 10px; font-size: 11px; } "
            "QComboBox QAbstractItemView { background: #0c141c; color: #f0fbff; selection-background-color: rgba(0,243,255,0.25); }"
        )

    @staticmethod
    def _micro_icon_qss() -> str:
        return (
            "QPushButton { background: rgba(255,255,255,0.09); color: #cde6ef; border: none; border-radius: 11px; font-weight: bold; } "
            "QPushButton:hover { background: rgba(255,255,255,0.22); color: #fff; }"
        )

    @staticmethod
    def _pill_btn_qss(highlight: bool = False) -> str:
        if highlight:
            return (
                "QPushButton { background: rgba(0,243,255,0.22); color: #ffffff; border: 1px solid #00f3ff; "
                "border-radius: 12px; padding: 5px 8px; font-size: 10px; font-weight: bold; } "
                "QPushButton:hover { background: rgba(0,243,255,0.38); }"
            )
        return (
            "QPushButton { background: rgba(255,255,255,0.07); color: #d8eef5; border: 1px solid rgba(255,255,255,0.11); "
            "border-radius: 12px; padding: 5px 5px; font-size: 10px; font-weight: bold; } "
            "QPushButton:hover { background: rgba(0,243,255,0.18); border: 1px solid rgba(0,243,255,0.55); color: #fff; }"
        )

    # ── Tray & Signals ─────────────────────────────────────────────────────────
    def _init_tray(self) -> None:
        self._tray = QSystemTrayIcon(self)
        try:
            from create_shortcut import generate_jarvis_icon
            cand = Path(__file__).resolve().parent.parent / "assets" / "jarvis.ico"
            if not cand.exists():
                generate_jarvis_icon(cand)
            if cand.exists():
                self._tray.setIcon(QIcon(str(cand)))
        except Exception:
            pass
        self._tray.setToolTip("J.A.R.V.I.S. AI Dynamic Island")
        menu = QMenu()
        menu.addAction("Expand Island", lambda: self._open_inline_page("expanded"))
        menu.addAction("Settings & Customize", lambda: self._open_inline_page("settings"))
        menu.addAction("Research Lab", lambda: self._open_inline_page("lab"))
        menu.addAction("Live Telemetry", lambda: self._open_inline_page("stats"))
        menu.addAction("Memory", lambda: self._open_inline_page("memory"))
        menu.addAction("📌 Create Desktop Shortcut", lambda: self._run_quick("shortcut"))
        menu.addAction("Run Setup Again", lambda: self._open_inline_page("setup"))
        menu.addSeparator()
        menu.addAction("Quit JARVIS", self._quit_app)
        self._tray.setContextMenu(menu)
        self._tray.activated.connect(lambda r: self._open_inline_page("expanded") if r in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick) else None)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self._tray.show()

    def _connect_signals(self) -> None:
        self.sig_audio_level.connect(self._on_audio_level)
        self.sig_status.connect(self._on_status)
        self.sig_chat_message.connect(self._on_chat_message)
        self.sig_tool_card.connect(self._on_tool_card)
        self.sig_alert.connect(self._on_alert)
        self.sig_confirm_request.connect(self._show_confirm_dialog)

        GLOBAL_AUDIO_MANAGER.add_level_callback(self.sig_audio_level.emit)
        GLOBAL_VOICE.add_viseme_callback(self.sig_audio_level.emit)
        GLOBAL_ENGINE.add_status_callback(self.sig_status.emit)
        GLOBAL_ENGINE.add_message_callback(self.sig_chat_message.emit)
        GLOBAL_ENGINE.add_tool_callback(self.sig_tool_card.emit)
        GLOBAL_ENGINE.add_alert_callback(self.sig_alert.emit)
        GLOBAL_SAFETY_GATE.register_gui_callbacks(show_cb=self.sig_confirm_request.emit, hide_cb=lambda: None)

        cb = QApplication.clipboard()
        if cb is not None:
            cb.dataChanged.connect(self._on_clipboard_changed)

    # ── Chat Bubbles, Memory, Lab & Telemetry Helpers ──────────────────────────
    def _append_chat_bubble(self, sender: str, text: str) -> None:
        is_user = sender.lower() == "user"
        lbl = QLabel(f"You: {text}" if is_user else text)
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
        # Bound visible bubbles cleanly
        while self._chat_lay.count() > 26:
            it = self._chat_lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        QTimer.singleShot(25, lambda: self._chat_scroll.verticalScrollBar().setValue(self._chat_scroll.verticalScrollBar().maximum()))

    def _reload_memory_list(self) -> None:
        while self._mem_list_lay.count():
            item = self._mem_list_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        facts = GLOBAL_MEMORY.get_all_facts()
        if not facts:
            empty = QLabel("Nothing saved yet — add anything above and I'll remember it.")
            empty.setStyleSheet("color: #8cb2c0; font-size: 11px;")
            self._mem_list_lay.addWidget(empty)
        for idx, entry in enumerate(reversed(facts[-20:])):
            fact_txt = str(entry.get("fact", ""))
            row = QFrame()
            row.setStyleSheet("QFrame { background: rgba(255,255,255,0.05); border-radius: 8px; }")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(9, 5, 6, 5)
            lbl = QLabel(fact_txt)
            lbl.setWordWrap(True)
            lbl.setStyleSheet("color: #eaf7fa; font-size: 10px; background: transparent;")
            rl.addWidget(lbl, stretch=1)
            btn_del = QPushButton("×")
            btn_del.setFixedSize(20, 20)
            btn_del.setStyleSheet(self._micro_icon_qss())
            btn_del.clicked.connect(lambda _c=False, ft=fact_txt: self._delete_memory_fact(ft))
            rl.addWidget(btn_del)
            self._mem_list_lay.addWidget(row)
        self._mem_list_lay.addStretch()

    def _add_memory_fact(self) -> None:
        txt = self.txt_mem_add.text().strip()
        if txt:
            GLOBAL_MEMORY.add_fact(txt)
            self.txt_mem_add.clear()
            self._reload_memory_list()

    def _delete_memory_fact(self, fact_text: str) -> None:
        try:
            GLOBAL_MEMORY._data["facts"] = [f for f in GLOBAL_MEMORY._data.get("facts", []) if f.get("fact") != fact_text]
            GLOBAL_MEMORY._save()
        except Exception:
            pass
        self._reload_memory_list()

    def _reload_reports_list(self) -> None:
        self.combo_reports.clear()
        if not _REPORTS_DIR.exists():
            self.txt_lab_view.setPlainText("No reports generated yet. Enter a topic above and click Research!")
            return
        files = sorted(_REPORTS_DIR.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not files:
            self.txt_lab_view.setPlainText("No reports generated yet. Enter a topic above and click Research!")
            return
        for f in files[:20]:
            self.combo_reports.addItem(f.name, str(f))

    def _open_selected_report(self) -> None:
        p = self.combo_reports.currentData()
        if not p:
            return
        try:
            self.txt_lab_view.setPlainText(Path(p).read_text(encoding="utf-8", errors="replace")[:8000])
        except Exception as exc:
            self.txt_lab_view.setPlainText(f"Could not read report: {exc}")

    def _run_research(self) -> None:
        topic = self.txt_lab_topic.text().strip()
        if not topic:
            return
        self.txt_lab_topic.clear()
        self.txt_lab_view.setPlainText(f"Researching '{topic}'... Check back in a moment or click Refresh.")
        GLOBAL_ENGINE.process_command(f"deep research on {topic}", source="island_lab")

    def _update_telemetry_bars(self) -> None:
        if not HAVE_PSUTIL:
            return
        cpu = int(round(psutil.cpu_percent(interval=None)))
        ram = psutil.virtual_memory()
        disk = psutil.disk_usage("C:\\") if Path("C:\\").exists() else psutil.disk_usage("/")
        bat = psutil.sensors_battery()

        self._stat_bars["cpu"].setValue(cpu)
        self._stat_meta["cpu"].setText(f"{cpu}% ({psutil.cpu_count()} threads)")
        self._stat_bars["ram"].setValue(int(round(ram.percent)))
        self._stat_meta["ram"].setText(f"{ram.used / (1024**3):.1f} / {ram.total / (1024**3):.1f} GB")
        self._stat_bars["disk"].setValue(int(round(disk.percent)))
        self._stat_meta["disk"].setText(f"{disk.free / (1024**3):.0f} GB free")
        if bat:
            self._stat_bars["bat"].setValue(int(round(bat.percent)))
            self._stat_meta["bat"].setText(f"{int(round(bat.percent))}% ({'Charging' if bat.power_plugged else 'Battery'})")
        else:
            self._stat_bars["bat"].setValue(100)
            self._stat_meta["bat"].setText("AC Power")

    # ── Live Customization ─────────────────────────────────────────────────────
    def _pick_theme_key(self, key: str) -> None:
        if key not in THEMES:
            return
        self._theme_key = key
        set_active_theme(key)
        theme = get_current_theme()
        self._accent_hex = theme["primary"]
        self._bg_rgb = _hex_to_rgb(theme["bg_dark"])
        self._inline_canvas.accent_hex = self._accent_hex
        self.lbl_deck_title.setStyleSheet(f"color: {self._accent_hex}; letter-spacing: 1px;")
        self.lbl_banner_badge.setStyleSheet(f"color: {self._accent_hex}; letter-spacing: 0.8px;")
        ti = self.combo_theme.findData(key)
        if ti >= 0 and self.combo_theme.currentIndex() != ti:
            self.combo_theme.blockSignals(True)
            self.combo_theme.setCurrentIndex(ti)
            self.combo_theme.blockSignals(False)
        self.update()

    def _preview_theme_live(self) -> None:
        k = self.combo_theme.currentData()
        if k:
            self._pick_theme_key(str(k))

    def _preview_opacity_live(self, val: int) -> None:
        self._opacity = max(0.45, min(1.0, val / 100.0))
        self.lbl_op_val.setText(f"Transparency ({val}%):")
        self.update()

    def _preview_margin_live(self, val: int) -> None:
        self._top_margin = val
        self.lbl_margin_val.setText(f"Top Offset ({val}px):")
        self._reposition()

    def _test_selected_voice(self, combo: QComboBox, name_edit: QLineEdit) -> None:
        raw = name_edit.text().strip() or get_first_name()
        first = raw.split()[0]
        v = combo.currentData()
        if v:
            GLOBAL_VOICE.set_voice(v)
        GLOBAL_VOICE.speak(f"Hey {first}! Checking how I sound — pretty chill, right?", priority=True)

    def _save_inline_settings(self) -> None:
        cfg = load_config()
        name = self.txt_set_name.text().strip()
        if name:
            cfg.setdefault("system", {})["user_name"] = name
        cfg.setdefault("ui", {})["theme"] = self._theme_key
        prov = self.combo_set_llm.currentText()
        p_cfg = cfg.setdefault("providers", {})
        p_cfg["llm_provider"] = prov
        p_cfg["gemini_api_key"] = self.txt_set_gemini.text().strip()
        alt = self.txt_set_altkey.text().strip()
        if alt:
            if prov in ("groq", "deepseek"):
                p_cfg[f"{prov}_api_key"] = alt
            else:
                p_cfg["openai_api_key"] = alt

        tts_p = self.combo_set_tts.currentText()
        v_cfg = cfg.setdefault("voice", {})
        v_cfg["tts_provider"] = tts_p
        GLOBAL_VOICE.set_provider(tts_p)
        sel_v = self.combo_set_voice.currentData()
        if sel_v:
            v_cfg["edge_voice"] = sel_v
            GLOBAL_VOICE.set_voice(sel_v)

        self._size_preset = self.combo_size.currentText()
        self._border_glow = self.chk_glow.isChecked()
        self._show_clock = self.chk_clock.isChecked()
        self._show_waveform = self.chk_wave.isChecked()
        self._detect_volume = self.chk_vol.isChecked()
        self._detect_battery = self.chk_bat.isChecked()
        self._detect_clipboard = self.chk_clip.isChecked()
        self._inline_canvas.show_clock = self._show_clock
        self._inline_canvas.show_waveform = self._show_waveform

        cfg["island"] = {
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
        ignored = [x.strip() for x in self.txt_set_ignored.text().split(",") if x.strip()]
        cfg.setdefault("notifications", {}).update({
            "announce_on_startup": self.chk_n_start.isChecked(),
            "live_toast_alerts": self.chk_n_toast.isChecked(),
            "live_voice_alerts": self.chk_n_voice.isChecked(),
            "privacy_hide_otp": self.chk_n_otp.isChecked(),
            "confirm_before_reply": self.chk_n_conf.isChecked(),
            "ignored_apps": ignored,
        })
        save_config(cfg)
        self._open_inline_page("expanded")

    def _finish_setup(self, save_fields: bool) -> None:
        if save_fields:
            cfg = load_config()
            nm = self.txt_su_name.text().strip()
            if nm:
                cfg.setdefault("system", {})["user_name"] = nm
            cfg.setdefault("ui", {})["theme"] = self._theme_key
            if self.txt_su_key.text().strip():
                cfg.setdefault("providers", {})["gemini_api_key"] = self.txt_su_key.text().strip()
            v = self.combo_su_voice.currentData()
            if v:
                cfg.setdefault("voice", {})["edge_voice"] = v
                GLOBAL_VOICE.set_voice(v)
            cfg.setdefault("island", {})["opacity"] = round(self._opacity, 2)
            cfg["island"]["setup_completed"] = True
            save_config(cfg)
            if self.chk_su_shortcut.isChecked():
                self._run_quick("shortcut")
        else:
            update_section("island", {"setup_completed": True})
        self._open_inline_page("expanded")

    # ── Live Sensors ───────────────────────────────────────────────────────────
    def _show_hud_pill(self, icon: str, label: str, progress: Optional[float] = None, ms: int = 2300) -> None:
        if self._mode in ("expanded", "settings", "memory", "setup", "lab", "stats", "speaking", "alert"):
            return
        self._inline_canvas.pill_icon = icon
        self._inline_canvas.pill_label = label
        self._inline_canvas.pill_progress = progress
        self._set_mode("hud_pill", auto_collapse_ms=ms)

    def _on_clipboard_changed(self) -> None:
        if not self._detect_clipboard:
            return
        try:
            txt = (QApplication.clipboard().text() or "").strip()
            if txt and txt != self._last_clip_text:
                self._last_clip_text = txt
                self._show_hud_pill("📋", f"Copied: {' '.join(txt.split())[:26]}", progress=None, ms=2200)
        except Exception:
            pass

    def _poll_volume(self) -> None:
        if not self._detect_volume:
            return
        try:
            if self._vol_endpoint is None:
                from ctypes import cast, POINTER
                from comtypes import CLSCTX_ALL
                from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
                devs = AudioUtilities.GetSpeakers()
                iface = devs.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                self._vol_endpoint = cast(iface, POINTER(IAudioEndpointVolume))
            pct = int(round(self._vol_endpoint.GetMasterVolumeLevelScalar() * 100))
            muted = bool(self._vol_endpoint.GetMute())
            if self._last_vol_pct is not None and (pct != self._last_vol_pct or muted != self._last_vol_muted):
                if muted:
                    self._show_hud_pill("🔇", "Muted", progress=0.0, ms=2100)
                else:
                    icon = "🔊" if pct >= 50 else ("🔉" if pct > 0 else "🔈")
                    self._show_hud_pill(icon, f"Vol {pct}%", progress=pct / 100.0, ms=2100)
            self._last_vol_pct = pct
            self._last_vol_muted = muted
        except Exception:
            pass

    def _poll_battery(self) -> None:
        if not HAVE_PSUTIL or not self._detect_battery:
            return
        try:
            bat = psutil.sensors_battery()
            if not bat:
                return
            plugged = bool(bat.power_plugged)
            pct = int(round(bat.percent))
            if self._last_bat_plugged is not None and plugged != self._last_bat_plugged:
                icon = "🔌" if plugged else "🔋"
                lbl = f"Charging • {pct}%" if plugged else f"Battery • {pct}%"
                self._show_hud_pill(icon, lbl, progress=pct / 100.0, ms=3000)
            elif not plugged and pct <= 18 and not self._last_bat_low_alert:
                self._last_bat_low_alert = True
                self._on_alert("health", "Low Battery", f"Battery is down to {pct}%, {get_first_name()} — plug in when you can!", "warning")
            elif plugged or pct > 22:
                self._last_bat_low_alert = False
            self._last_bat_plugged = plugged
        except Exception:
            pass

    # ── Morphing & Positioning ─────────────────────────────────────────────────
    def _open_inline_page(self, mode: str) -> None:
        idx_map = {"expanded": 0, "settings": 1, "memory": 2, "setup": 3, "lab": 4, "stats": 5}
        if mode == "memory":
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

    def _check_outside_click(self) -> None:
        """Collapses the expanded Dynamic Island when clicking anywhere outside it on Windows."""
        if self._mode not in _FIXED_HEIGHT_MODES:
            self._outside_timer.stop()
            return
        if time.monotonic() - self._opened_at_mono < 0.28:
            return
        # Don't collapse while a dropdown menu, combo popup, or confirmation dialog is open
        if QApplication.activePopupWidget() is not None or QApplication.activeModalWidget() is not None:
            return
        try:
            import ctypes
            is_down = bool(ctypes.windll.user32.GetAsyncKeyState(0x01) & 0x8000)
        except Exception:
            return
        if is_down and not self._outside_was_down:
            if not self.frameGeometry().contains(QCursor.pos()):
                self._outside_timer.stop()
                self._collapse_to_compact()
        self._outside_was_down = is_down

    def _sync_overlay_visibility(self) -> None:
        self._inline_canvas.setVisible(self._mode in ("compact", "listening", "thinking", "hud_pill"))
        self._banner.setVisible(self._mode in ("speaking", "alert"))
        self._stack.setVisible(self._mode in _FIXED_HEIGHT_MODES)

    def _reposition(self) -> None:
        screen = QApplication.primaryScreen()
        if not screen:
            return
        geo = screen.availableGeometry()
        x = geo.left() + (geo.width() - self.width()) // 2 + self._user_offset_x
        y = geo.top() + self._top_margin + self._user_offset_y
        x = max(geo.left() + 6, min(x, geo.right() - self.width() - 6))
        y = max(geo.top() + 4, min(y, geo.bottom() - self.height() - 6))
        self.move(x, y)

    def _tick(self) -> None:
        self._phase += 0.055
        self._audio_level += (self._target_level - self._audio_level) * 0.28

        dw = self._tgt_w - self._cur_w
        dh = self._tgt_h - self._cur_h
        dr = self._tgt_r - self._cur_r
        if abs(dw) > 0.3 or abs(dh) > 0.3 or abs(dr) > 0.2:
            ease = 0.24
            self._cur_w += dw * ease
            self._cur_h += dh * ease
            self._cur_r += dr * ease
            iw, ih = max(120, int(round(self._cur_w))), max(34, int(round(self._cur_h)))
            self.resize(iw, ih)
            self._inline_canvas.setGeometry(0, 0, iw, ih)
            self._banner.setGeometry(0, 0, iw, ih)
            self._stack.setGeometry(0, 0, iw, ih)
            self._reposition()

        self._inline_canvas.phase = self._phase
        self._inline_canvas.audio_level = self._audio_level
        if self._inline_canvas.isVisible():
            self._inline_canvas.update()
        self.update()

    def _refresh_sensors_and_clock(self) -> None:
        self._inline_canvas.clock_text = time.strftime("%I:%M").lstrip("0")
        if HAVE_PSUTIL:
            cpu = psutil.cpu_percent(interval=None)
            ram = psutil.virtual_memory().percent
            bat = psutil.sensors_battery()
            b_txt = f" • BAT {bat.percent:.0f}%" if bat else ""
            self.lbl_deck_telem.setText(f"CPU {cpu:.0f}% • RAM {ram:.0f}%{b_txt}")
            if self._mode == "stats":
                self._update_telemetry_bars()
        self._poll_volume()
        self._poll_battery()

    def _collapse_to_compact(self) -> None:
        self._active_alert = None
        if self._status_text == "VOCALIZING":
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
        self._target_level = max(0.0, min(1.0, float(level)))

    @pyqtSlot(str)
    def _on_status(self, status: str) -> None:
        up = (status or "").upper()
        self._status_text = up
        self.lbl_deck_state.setText("LISTENING" if "LISTEN" in up else ("SPEAKING" if "VOCAL" in up else ("THINKING" if "THINK" in up else up[:14])))
        if self._mode in _FIXED_HEIGHT_MODES:
            return
        if "THINK" in up:
            self._set_mode("thinking")
        elif "VOCAL" in up:
            self.lbl_banner_badge.setText("◈ J.A.R.V.I.S. • SPEAKING")
            self.lbl_banner_body.setText(self._last_reply[:165] + ("…" if len(self._last_reply) > 165 else ""))
            self.btn_banner_action.setText("Stop")
            self._set_mode("speaking")
        elif "LISTEN" in up and self._mode not in ("alert", "speaking"):
            self._set_mode("listening")
        elif self._mode in ("listening", "thinking"):
            self._set_mode("compact")
        elif self._mode == "speaking":
            self._collapse_timer.start(4500)

    @pyqtSlot(str, str)
    def _on_chat_message(self, sender: str, text: str) -> None:
        clean = " ".join((text or "").strip().split())
        if not clean:
            return
        self._chat_turns.append((sender, clean))
        if len(self._chat_turns) > 40:
            self._chat_turns = self._chat_turns[-40:]
        self._append_chat_bubble(sender, clean)
        if sender.lower() != "user":
            self._last_reply = clean
            if self._mode not in _FIXED_HEIGHT_MODES:
                self.lbl_banner_badge.setText("◈ J.A.R.V.I.S.")
                self.lbl_banner_body.setText(clean[:165] + ("…" if len(clean) > 165 else ""))
                self.btn_banner_action.setText("Open")
                self._set_mode("speaking", auto_collapse_ms=7500)

    @pyqtSlot(str, dict, object)
    def _on_tool_card(self, tool_name: str, _args: dict, result: object) -> None:
        status = getattr(result, "status", "done")
        self.lbl_deck_state.setText(f"{tool_name.upper()} • {status.upper()}"[:22])

    @pyqtSlot(str, str, str, str)
    def _on_alert(self, category: str, title: str, message: str, severity: str) -> None:
        self._active_alert = (category, title, message, severity)
        sev_color = {"critical": "#ff0055", "warning": "#ffb700"}.get(severity.lower(), self._accent_hex)
        icon = {"health": "⚡", "reminder": "⏰", "proactive": "🔔"}.get(category.lower(), "◈")
        self.lbl_banner_badge.setStyleSheet(f"color: {sev_color}; letter-spacing: 0.8px;")
        self.lbl_banner_badge.setText(f"{icon} {category.upper()} // {title[:26]}")
        self.lbl_banner_body.setText((message or "")[:165])
        self.btn_banner_action.setText("Read" if "notif" in (title + message).lower() or "popup" in title.lower() else "Open")
        if self._mode not in _FIXED_HEIGHT_MODES:
            self._set_mode("alert", auto_collapse_ms=9000 if severity == "critical" else 7500)

    def _on_banner_action(self) -> None:
        lbl = self.btn_banner_action.text().lower()
        if lbl == "stop":
            GLOBAL_VOICE.stop()
            self._collapse_to_compact()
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

    def _run_quick(self, key: str) -> None:
        first = get_first_name()
        if key == "listen":
            GLOBAL_AUDIO_MANAGER.set_muted(False)
            GLOBAL_STT.set_muted(False)
            GLOBAL_STT.set_paused(False)
            GLOBAL_WAKE.wake("island_button")
            GLOBAL_ENGINE.speak(f"I'm all ears, {first}!")
            if self._mode not in _FIXED_HEIGHT_MODES:
                self._set_mode("listening")
        elif key == "mute":
            new_mute = not GLOBAL_AUDIO_MANAGER.is_muted
            GLOBAL_AUDIO_MANAGER.set_muted(new_mute)
            GLOBAL_STT.set_muted(new_mute)
            self.btn_mute.setText("🔊" if new_mute else "🔇")
            GLOBAL_ENGINE.speak(f"Gotcha {first}, mic's muted." if new_mute else "Mic's back on!")
        elif key == "alerts":
            GLOBAL_ENGINE.process_command("check notifications", source="island")
        elif key == "hand_gesture":
            GLOBAL_ENGINE.process_command("toggle hand gesture", source="island")
        elif key == "scan_screen":
            GLOBAL_ENGINE.process_command("what is on my screen", source="island")
        elif key == "scan_camera":
            GLOBAL_ENGINE.process_command("Take an optical webcam snapshot", source="island")
        elif key == "briefing":
            GLOBAL_ENGINE.process_command("Generate the executive morning briefing", source="island")
        elif key == "diagnostics":
            GLOBAL_ENGINE.process_command("run diagnostics", source="island")
        elif key == "undo":
            from core.undo_system import GLOBAL_UNDO
            _ok, msg = GLOBAL_UNDO.pop_and_undo()
            GLOBAL_ENGINE.speak(msg)
            self._on_chat_message("assistant", msg)
        elif key in ("settings", "memory", "lab", "stats"):
            self._open_inline_page(key)
        elif key == "shortcut":
            from create_shortcut import create_desktop_shortcut
            ok, msg = create_desktop_shortcut()
            QMessageBox.information(self, "Desktop Shortcut", msg if ok else f"Could not create shortcut: {msg}")

    def _show_confirm_dialog(self, title: str, details: str) -> None:
        res = QMessageBox.warning(
            self, title, f"{details}\n\nShould I go ahead with this, {get_first_name()}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        GLOBAL_SAFETY_GATE.respond(res == QMessageBox.StandardButton.Yes)

    def _quit_app(self) -> None:
        try:
            GLOBAL_ENGINE.stop()
        except Exception:
            pass
        try:
            self._tray.hide()
        except Exception:
            pass
        QApplication.quit()

    # ── Mouse & Paint ──────────────────────────────────────────────────────────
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
            menu.setStyleSheet(
                "QMenu { background: #07111a; color: #e8f7fa; border: 1px solid #00f3ff; border-radius: 8px; padding: 5px; } "
                "QMenu::item:selected { background: rgba(0,243,255,0.22); }"
            )
            menu.addAction("⚡ Expand / Collapse", lambda: self._collapse_to_compact() if self._mode in _FIXED_HEIGHT_MODES else self._open_inline_page("expanded"))
            menu.addAction("⚙ Settings & Customize", lambda: self._open_inline_page("settings"))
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
            b_col = QColor(border_hex)
            b_alpha = 225 if self._mode != "compact" else int(125 + 55 * math.sin(self._phase * 2.0))
            b_col.setAlpha(max(80, min(255, b_alpha)))
            painter.setPen(QPen(b_col, 1.4 if self._mode != "compact" else 1.15))
            painter.drawPath(path)
        else:
            painter.setPen(QPen(QColor(255, 255, 255, 45), 1.0))
            painter.drawPath(path)
