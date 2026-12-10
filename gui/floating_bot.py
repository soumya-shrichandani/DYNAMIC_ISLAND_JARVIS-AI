"""
JARVIS - Floating Desktop AI Companion Bot Widget & Live Reply / Health Toast Bubble
A sleek, draggable, always-on-top translucent holographic orb that stays on screen when the
main window is minimized, displaying live heard/replied bubbles and system health toasts.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# =========================================================================================
"""

from __future__ import annotations

import math
from typing import Optional

from PyQt6.QtCore import (
    QEasingCurve, QPoint, QPropertyAnimation, QRectF, Qt, QTimer, pyqtSignal
)
from PyQt6.QtGui import (
    QBrush, QColor, QFont, QMouseEvent, QPainter, QPainterPath, QPen,
    QRadialGradient
)
from PyQt6.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton,
    QVBoxLayout, QWidget
)

from config import get_user_name
from gui.theme_engine import get_current_theme


class FloatingBubbleWidget(QWidget):
    """Non-focus-stealing cyber-glass speech bubble & system health toast anchored next to the orb."""

    clicked = pyqtSignal()

    def __init__(self, anchor_widget: "FloatingBotWidget"):
        super().__init__(None)
        self._anchor = anchor_widget
        self._accent_hex = "#00f3ff"
        self._hovered = False

        self.setWindowTitle("JARVIS Live Bubble")
        self.setFixedWidth(320)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

        self._build_ui()

        self._fade_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade_anim.finished.connect(self._on_fade_finished)
        self._fading_out = False

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.fade_out)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 10, 12, 10)
        root.setSpacing(5)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(6)

        self.lbl_badge = QLabel("J.A.R.V.I.S.")
        self.lbl_badge.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        top_row.addWidget(self.lbl_badge)

        top_row.addStretch()

        self.btn_close = QPushButton("✕")
        self.btn_close.setFixedSize(18, 18)
        self.btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_close.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                color: #709aa8;
                font-size: 10px;
                font-weight: bold;
            }
            QPushButton:hover { color: #ffffff; }
        """)
        self.btn_close.clicked.connect(self.hide_immediately)
        top_row.addWidget(self.btn_close)
        root.addLayout(top_row)

        self.lbl_heard = QLabel("")
        self.lbl_heard.setFont(QFont("Segoe UI", 8))
        self.lbl_heard.setWordWrap(True)
        self.lbl_heard.hide()
        root.addWidget(self.lbl_heard)

        self.lbl_body = QLabel("")
        self.lbl_body.setFont(QFont("Segoe UI", 9, QFont.Weight.Medium))
        self.lbl_body.setWordWrap(True)
        root.addWidget(self.lbl_body)

    def show_message(
        self,
        badge: str,
        body: str,
        heard_line: str = "",
        severity: str = "info",
        duration_ms: int = 7500,
    ) -> None:
        theme = get_current_theme()
        if severity == "critical":
            self._accent_hex = theme["danger"]
        elif severity == "warning":
            self._accent_hex = theme["warning"]
        elif severity == "success":
            self._accent_hex = theme["success"]
        elif severity == "user":
            self._accent_hex = theme["secondary"]
        else:
            self._accent_hex = theme["primary"]

        self.lbl_badge.setText(badge.upper())
        self.lbl_badge.setStyleSheet(f"color: {self._accent_hex}; letter-spacing: 0.8px;")

        if heard_line:
            clean_heard = heard_line.strip().replace("\n", " ")
            if len(clean_heard) > 85:
                clean_heard = clean_heard[:82] + "..."
            self.lbl_heard.setText(f"Heard: “{clean_heard}”")
            self.lbl_heard.setStyleSheet(f"color: {theme['text_dim']}; font-style: italic;")
            self.lbl_heard.show()
        else:
            self.lbl_heard.hide()

        clean_body = (body or "").strip()
        if len(clean_body) > 260:
            clean_body = clean_body[:257] + "..."
        self.lbl_body.setText(clean_body)
        self.lbl_body.setStyleSheet(f"color: {theme['text_main']};")

        self.adjustSize()
        self.setFixedWidth(320)
        self.reposition()

        self._fading_out = False
        self._fade_anim.stop()
        if not self.isVisible():
            self.setWindowOpacity(0.0)
            self.show()
        self.raise_()

        self._fade_anim.setDuration(220)
        self._fade_anim.setStartValue(float(self.windowOpacity()))
        self._fade_anim.setEndValue(1.0)
        self._fade_anim.start()

        if duration_ms > 0:
            self._hide_timer.start(duration_ms)

    def reposition(self) -> None:
        if not self._anchor:
            return
        screen = QApplication.screenAt(self._anchor.frameGeometry().center()) or QApplication.primaryScreen()
        if not screen:
            return
        avail = screen.availableGeometry()
        anchor_rect = self._anchor.frameGeometry()
        bw = self.width()
        bh = max(72, self.sizeHint().height())
        self.resize(bw, bh)

        gap = 10
        # Prefer placing on the left side of the orb; flip to right if near left screen edge
        if anchor_rect.left() - bw - gap >= avail.left():
            x = anchor_rect.left() - bw - gap
        else:
            x = min(avail.right() - bw - 8, anchor_rect.right() + gap)

        y = anchor_rect.center().y() - (bh // 2)
        y = max(avail.top() + 8, min(avail.bottom() - bh - 8, y))
        self.move(x, y)

    def fade_out(self) -> None:
        if self._hovered or not self.isVisible():
            return
        self._fading_out = True
        self._fade_anim.stop()
        self._fade_anim.setDuration(420)
        self._fade_anim.setStartValue(float(self.windowOpacity()))
        self._fade_anim.setEndValue(0.0)
        self._fade_anim.start()

    def hide_immediately(self) -> None:
        self._hide_timer.stop()
        self._fade_anim.stop()
        self._fading_out = False
        self.hide()

    def _on_fade_finished(self) -> None:
        if self._fading_out:
            self._fading_out = False
            self.hide()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self._hide_timer.stop()
        if self._fading_out:
            self._fading_out = False
            self._fade_anim.stop()
            self.setWindowOpacity(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        if self.isVisible():
            self._hide_timer.start(3000)
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
            event.accept()
            return
        super().mousePressEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(1.5, 1.5, float(self.width()) - 3.0, float(self.height()) - 3.0)
        path = QPainterPath()
        path.addRoundedRect(rect, 12.0, 12.0)

        # Cyber-glass backdrop
        painter.fillPath(path, QBrush(QColor(6, 18, 32, 232)))

        # Crisp border tinted with severity / theme accent
        accent = QColor(self._accent_hex)
        border = QColor(accent)
        border.setAlpha(185)
        painter.setPen(QPen(border, 1.4))
        painter.drawPath(path)

        # Glowing left status bar
        bar_rect = QRectF(3.5, 10.0, 3.2, max(12.0, float(self.height()) - 20.0))
        bar_path = QPainterPath()
        bar_path.addRoundedRect(bar_rect, 1.6, 1.6)
        painter.fillPath(bar_path, QBrush(accent))


class FloatingBotWidget(QWidget):
    """Movable on-top holographic orb companion for the desktop."""

    restore_main_window_requested = pyqtSignal()
    command_submitted = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("JARVIS Assistant Orb")
        self.setFixedSize(140, 160)

        # Frameless, translucent, and stays on top of all windows
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self._drag_pos = QPoint()
        self._audio_level = 0.0
        self._target_level = 0.0
        self._phase = 0.0
        self._state = "ONLINE"  # "ONLINE", "LISTENING", "SPEAKING", "THINKING"
        self._input_visible = False
        self._alerts_muted = False
        self._last_heard = ""
        self._last_alert_payload: Optional[tuple[str, str, str, str]] = None

        self.bubble = FloatingBubbleWidget(self)
        self.bubble.clicked.connect(self.restore_main_window_requested.emit)

        # Position in bottom-right corner by default
        self._init_position()
        self._init_ui()

        # 60 FPS animation timer
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animate)
        self._timer.start(16)

    def _init_position(self) -> None:
        screen = QApplication.primaryScreen()
        if screen:
            geom = screen.availableGeometry()
            x = geom.width() - self.width() - 30
            y = geom.height() - self.height() - 40
            self.move(x, y)

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        layout.addStretch(1)

        self.mini_input = QLineEdit(self)
        self.mini_input.setPlaceholderText("Ask Jarvis...")
        self.mini_input.setStyleSheet("""
            QLineEdit {
                background: rgba(3, 10, 20, 0.92);
                border: 1px solid #00f3ff;
                border-radius: 12px;
                color: #e0f7fa;
                padding: 4px 10px;
                font-size: 11px;
                font-family: 'Segoe UI', sans-serif;
            }
        """)
        self.mini_input.returnPressed.connect(self._on_command_entered)
        self.mini_input.hide()
        layout.addWidget(self.mini_input)

    # =========================================================================================
    # >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
    # =========================================================================================

    def set_audio_level(self, level: float) -> None:
        """Injects live audio amplitude (0.0 to 1.0) to pulse the orb."""
        self._target_level = max(0.0, min(1.0, level))

    def set_state(self, state: str) -> None:
        """Updates bot operational state."""
        self._state = state.upper()
        self.update()

    def show_speech_bubble(self, sender: str, text: str) -> None:
        """Shows a sleek cyber-glass bubble beside the orb with what JARVIS heard and replied."""
        if not self.isVisible():
            return
        clean = (text or "").strip()
        if not clean:
            return

        if sender.lower() == "user":
            self._last_heard = clean
            self.bubble.show_message(
                badge=f"Heard • {get_user_name()}",
                body=f"“{clean}”",
                severity="user",
                duration_ms=4500,
            )
        else:
            self.bubble.show_message(
                badge="J.A.R.V.I.S. Reply",
                body=clean,
                heard_line=self._last_heard,
                severity="info",
                duration_ms=8500,
            )
            self._last_heard = ""

    def show_toast(self, category: str, title: str, message: str, severity: str = "info") -> None:
        """Shows live system health (CPU/RAM/Temp/Battery), reminder, or proactive alerts."""
        self._last_alert_payload = (category, title, message, severity)
        if self._alerts_muted or not self.isVisible():
            return
        cat_tag = category.upper()
        icon = {
            "health": "⚡",
            "reminder": "⏰",
            "proactive": "💡",
        }.get(category.lower(), "◈")
        self.bubble.show_message(
            badge=f"{icon} {cat_tag} // {title}",
            body=message,
            severity=severity,
            duration_ms=9500 if severity == "critical" else 7500,
        )

    def _animate(self) -> None:
        self._phase += 0.045
        self._audio_level += (self._target_level - self._audio_level) * 0.25
        self.update()

    def _on_command_entered(self) -> None:
        cmd = self.mini_input.text().strip()
        if cmd:
            self.command_submitted.emit(cmd)
            self.mini_input.clear()
            self.mini_input.hide()
            self._input_visible = False

    def moveEvent(self, event) -> None:
        super().moveEvent(event)
        if self.bubble.isVisible():
            self.bubble.reposition()

    def hideEvent(self, event) -> None:
        self.bubble.hide_immediately()
        super().hideEvent(event)

    def closeEvent(self, event) -> None:
        self.bubble.hide_immediately()
        self.bubble.close()
        super().closeEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self._show_context_menu(event.globalPosition().toPoint())

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if event.buttons() == Qt.MouseButton.LeftButton and not self._drag_pos.isNull():
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_pos = QPoint()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.restore_main_window_requested.emit()

    def _show_context_menu(self, global_pos: QPoint) -> None:
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: rgba(5, 16, 28, 0.95);
                color: #e0f7fa;
                border: 1px solid #00f3ff;
                border-radius: 6px;
                padding: 6px;
                font-size: 12px;
            }
            QMenu::item:selected {
                background-color: rgba(0, 243, 255, 0.25);
                color: #ffffff;
            }
        """)

        act_restore = menu.addAction("🖥️ Open Command Center")
        act_input = menu.addAction("💬 Quick Command Bar")
        act_gesture = menu.addAction("🖐️ Hand Gesture Workstation")
        act_shortcut = menu.addAction("📌 Create Desktop Shortcut")
        menu.addSeparator()
        act_health_toast = menu.addAction("🩺 Live Health & Toast Check")
        mute_lbl = "🔔 Unmute Health Toasts" if self._alerts_muted else "🔕 Mute Health Toasts"
        act_mute_alerts = menu.addAction(mute_lbl)
        menu.addSeparator()
        act_briefing = menu.addAction("📰 Executive Briefing")
        act_diag = menu.addAction("⚡ Diagnostics")
        act_screenshot = menu.addAction("📸 Capture Screenshot")
        act_hide = menu.addAction("✕ Hide to Tray")

        action = menu.exec(global_pos)
        if action == act_restore:
            self.restore_main_window_requested.emit()
        elif action == act_input:
            self._input_visible = not self._input_visible
            self.mini_input.setVisible(self._input_visible)
            if self._input_visible:
                self.mini_input.setFocus()
        elif action == act_gesture:
            self.command_submitted.emit("activate hand gesture")
        elif action == act_shortcut:
            self.command_submitted.emit("create desktop shortcut")
        elif action == act_health_toast:
            self._show_live_health_snapshot_toast()
        elif action == act_mute_alerts:
            self._alerts_muted = not self._alerts_muted
        elif action == act_briefing:
            self.command_submitted.emit("morning briefing")
        elif action == act_diag:
            self.command_submitted.emit("diagnostics")
        elif action == act_screenshot:
            self.command_submitted.emit("take screenshot")
        elif action == act_hide:
            self.hide()

    def _show_live_health_snapshot_toast(self) -> None:
        try:
            from actions.system_monitor import get_system_status
            import psutil
            st = get_system_status()
            batt = psutil.sensors_battery()
            batt_txt = f" | Battery {batt.percent:.0f}%" if batt else ""
            temp_txt = f" | Temp {st['cpu_temp_c']}°C" if st.get("cpu_temp_c") else ""
            msg = f"CPU {st['cpu_percent']}% | RAM {st['ram_percent']}% ({st['ram_used_gb']}/{st['ram_total_gb']} GB){temp_txt}{batt_txt}"
            self.bubble.show_message("⚡ HEALTH // LIVE SNAPSHOT", msg, severity="success", duration_ms=7000)
        except Exception as exc:
            self.bubble.show_message("⚡ HEALTH // STATUS", f"Monitoring active ({exc})", severity="info", duration_ms=5000)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        theme = get_current_theme()
        p_col = QColor(theme["primary"])
        s_col = QColor(theme["secondary"])

        w = float(self.width())
        h = float(self.height())
        cx = w / 2.0
        cy = 55.0
        base_radius = 42.0

        halo_r = base_radius * (1.1 + 0.35 * self._audio_level)
        halo_grad = QRadialGradient(cx, cy, halo_r)
        c_glow = QColor(p_col)
        c_glow.setAlpha(int(30 + 80 * self._audio_level))
        halo_grad.setColorAt(0.0, c_glow)
        halo_grad.setColorAt(0.75, QColor(0, 0, 0, 0))
        painter.setBrush(QBrush(halo_grad))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(cx - halo_r, cy - halo_r, halo_r * 2, halo_r * 2))

        painter.save()
        painter.translate(cx, cy)
        painter.rotate(math.degrees(self._phase))
        pen_ring = QPen(p_col, 2.0)
        pen_ring.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen_ring)
        painter.drawEllipse(QRectF(-base_radius, -base_radius, base_radius * 2, base_radius * 2))
        painter.restore()

        painter.save()
        painter.translate(cx, cy)
        painter.rotate(math.degrees(-self._phase * 1.5))
        painter.scale(0.8, 1.0)
        pen_inner = QPen(s_col, 1.6)
        painter.setPen(pen_inner)
        r_in = base_radius * 0.72
        painter.drawEllipse(QRectF(-r_in, -r_in, r_in * 2, r_in * 2))
        painter.restore()

        core_r = base_radius * (0.35 + 0.3 * self._audio_level)
        core_grad = QRadialGradient(cx, cy, core_r)
        core_grad.setColorAt(0.0, QColor("#ffffff"))
        c1 = QColor(p_col)
        c1.setAlpha(240)
        core_grad.setColorAt(0.5, c1)
        core_grad.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setBrush(QBrush(core_grad))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(cx - core_r, cy - core_r, core_r * 2, core_r * 2))

        painter.setPen(QPen(QColor(theme["primary"])))
        font = QFont("Consolas", 9, QFont.Weight.Bold)
        painter.setFont(font)
        painter.drawText(QRectF(0, cy + base_radius + 6, w, 16), Qt.AlignmentFlag.AlignCenter, "J.A.R.V.I.S.")

        state_col = QColor(theme["success"] if self._state in ("ONLINE", "LISTENING") else theme["warning"])
        painter.setPen(QPen(state_col))
        font_s = QFont("Segoe UI", 7, QFont.Weight.Bold)
        painter.setFont(font_s)
        painter.drawText(QRectF(0, cy + base_radius + 22, w, 14), Qt.AlignmentFlag.AlignCenter, f"● {self._state}")
