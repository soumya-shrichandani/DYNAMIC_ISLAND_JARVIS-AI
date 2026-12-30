"""
JARVIS - Instant Snip-Region Screen Selector Overlay
Lightweight translucent cyber-glass overlay allowing users to drag and crop any region
of their screen so JARVIS can explain just that diagram, math problem, paragraph, or error.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# =========================================================================================
"""

from __future__ import annotations

import time
import uuid
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QPoint, QRect, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QFont,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPen,
    QPixmap,
)
from PyQt6.QtWidgets import QApplication, QWidget

from gui.theme_engine import parse_color

TEMP_DIR = Path(__file__).resolve().parent.parent / "config" / "temp"


class SnipOverlay(QWidget):
    """Frameless frozen-screen region picker with glowing accent selection frame."""

    snip_captured = pyqtSignal(str)
    snip_cancelled = pyqtSignal()

    def __init__(self, accent_hex: str = "#00f3ff"):
        super().__init__(None)
        self._accent = parse_color(accent_hex, "#00f3ff")
        self._dragging = False
        self._start = QPoint()
        self._end = QPoint()
        self._done = False

        self.setWindowTitle("JARVIS Snip & Explain")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setCursor(QCursor(Qt.CursorShape.CrossCursor))

        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        geo = screen.geometry() if screen else QRect(0, 0, 1920, 1080)
        self.setGeometry(geo)

        # Grab a crisp frozen snapshot of the active monitor under the cursor
        self._snapshot: Optional[QPixmap] = None
        if screen is not None:
            self._snapshot = screen.grabWindow(0)

    def _selection_rect(self) -> QRect:
        return QRect(self._start, self._end).normalized()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        if self._snapshot is not None:
            p.drawPixmap(self.rect(), self._snapshot)

        # Dark cyber-glass veil over non-selected desktop
        veil = QColor(4, 10, 18, 138)
        sel = self._selection_rect() if self._dragging or (not self._start.isNull() and not self._end.isNull()) else QRect()
        if sel.width() > 2 and sel.height() > 2:
            # Draw scrim in 4 bands around the clear cutout window
            w, h = self.width(), self.height()
            p.fillRect(0, 0, w, sel.top(), veil)
            p.fillRect(0, sel.bottom() + 1, w, h - sel.bottom() - 1, veil)
            p.fillRect(0, sel.top(), sel.left(), sel.height() + 1, veil)
            p.fillRect(sel.right() + 1, sel.top(), w - sel.right() - 1, sel.height() + 1, veil)

            # Glowing selection frame + corner L-brackets
            pen = QPen(self._accent, 2.0)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(QRectF(sel).adjusted(0.5, 0.5, -0.5, -0.5))

            bl = 14
            bp = QPen(QColor("#ffffff"), 2.4)
            p.setPen(bp)
            l, t, r, b = sel.left(), sel.top(), sel.right(), sel.bottom()
            p.drawLine(l, t + bl, l, t)
            p.drawLine(l, t, l + bl, t)
            p.drawLine(r - bl, t, r, t)
            p.drawLine(r, t, r, t + bl)
            p.drawLine(l, b - bl, l, b)
            p.drawLine(l, b, l + bl, b)
            p.drawLine(r - bl, b, r, b)
            p.drawLine(r, b - bl, r, b)

            # Pixel dimension badge (clamped safely inside screen bounds)
            badge_txt = f"{sel.width()} × {sel.height()} px"
            p.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
            bw = p.fontMetrics().horizontalAdvance(badge_txt) + 14
            bx = max(8.0, min(float(sel.left()), float(self.width() - bw - 8)))
            by = float(sel.top() - 26) if sel.top() > 34 else min(float(self.height() - 26), float(sel.bottom() + 8))
            brect = QRectF(bx, by, bw, 20)
            p.setBrush(QBrush(QColor(5, 14, 24, 225)))
            p.setPen(QPen(self._accent, 1.0))
            p.drawRoundedRect(brect, 4, 4)
            p.setPen(QColor("#ffffff"))
            p.drawText(brect, Qt.AlignmentFlag.AlignCenter, badge_txt)
        else:
            p.fillRect(self.rect(), veil)

        # Top hint pill
        hint = "✂  Drag to select any part to explain   •   Esc / Right-Click to cancel"
        p.setFont(QFont("Segoe UI", 10, QFont.Weight.DemiBold))
        hw = p.fontMetrics().horizontalAdvance(hint) + 30
        hx = (self.width() - hw) / 2.0
        hrect = QRectF(hx, 18.0, hw, 34.0)
        p.setBrush(QBrush(QColor(6, 14, 24, 228)))
        p.setPen(QPen(self._accent, 1.3))
        p.drawRoundedRect(hrect, 17.0, 17.0)
        p.setPen(QColor("#eefaff"))
        p.drawText(hrect, Qt.AlignmentFlag.AlignCenter, hint)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self._cancel()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._start = event.position().toPoint()
            self._end = self._start
            self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging:
            self._end = event.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton or not self._dragging:
            return
        self._dragging = False
        self._end = event.position().toPoint()
        sel = self._selection_rect()
        if sel.width() < 20 or sel.height() < 20:
            self._cancel()
            return

        if self._snapshot is None:
            self._cancel()
            return

        # Map logical widget coordinates cleanly onto real DPR snapshot pixels
        sx = self._snapshot.width() / max(1, self.width())
        sy = self._snapshot.height() / max(1, self.height())
        crop_rect = QRect(
            int(round(sel.left() * sx)),
            int(round(sel.top() * sy)),
            max(1, int(round(sel.width() * sx))),
            max(1, int(round(sel.height() * sy))),
        ).intersected(self._snapshot.rect())

        cropped = self._snapshot.copy(crop_rect)
        TEMP_DIR.mkdir(parents=True, exist_ok=True)
        out_path = TEMP_DIR / f"snip_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.png"
        ok = cropped.save(str(out_path), "PNG")
        self._done = True
        self.hide()
        if ok and out_path.exists():
            self.snip_captured.emit(str(out_path))
        else:
            self.snip_cancelled.emit()
        self.close()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self._cancel()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event) -> None:
        if not self._done:
            self._done = True
            self.snip_cancelled.emit()
        super().closeEvent(event)

    def _cancel(self) -> None:
        if self._done:
            return
        self._done = True
        self.hide()
        self.snip_cancelled.emit()
        self.close()
