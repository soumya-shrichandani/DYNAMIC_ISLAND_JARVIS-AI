"""
JARVIS - Visual Guide Overlay (PyQt6 Click-Through Pointer & Callout)
Draws an animated glowing bounding box, corner brackets, directional arrow, and step label
directly on top of any app WITHOUT clicking or stealing keyboard focus.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import math
from typing import Optional

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QApplication, QWidget

from gui.theme_engine import get_current_theme, parse_color


class GuideOverlay(QWidget):
    """Transparent click-through overlay highlighting exactly where to click or type."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

        self._target_rect: Optional[QRectF] = None  # Widget-local coordinates
        self._label: str = ""
        self._step_text: str = ""
        self._accent = QColor("#00f3ff")
        self._phase: float = 0.0

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(50)  # 20 FPS smooth pulse; stopped completely when hidden
        self._anim_timer.timeout.connect(self._tick)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.clear_guide)

    def _tick(self) -> None:
        self._phase += 0.22
        if self._phase > math.tau * 100:
            self._phase = 0.0
        self.update()

    def highlight_rect(
        self,
        left: int,
        top: int,
        width: int,
        height: int,
        label: str = "Click here",
        step_text: str = "",
        duration_s: float = 6.0,
    ) -> None:
        """Highlights a logical desktop rectangle on the matching monitor without taking focus."""
        theme = get_current_theme()
        self._accent = parse_color(theme.get("primary", "#00f3ff"), QColor("#00f3ff"))

        w = max(24, int(width))
        h = max(24, int(height))
        cx, cy = int(left) + w // 2, int(top) + h // 2

        screen = QApplication.screenAt(QPointF(cx, cy).toPoint()) or QApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.geometry()
        dpr = max(1.0, float(screen.devicePixelRatio()))

        # Convert logical physical screen coordinates cleanly if Qt reports scaled geometry.
        local_x = (left - geo.left()) / dpr if (left > geo.right() or top > geo.bottom()) else (left - geo.left())
        local_y = (top - geo.top()) / dpr if (left > geo.right() or top > geo.bottom()) else (top - geo.top())
        local_w = w / dpr if (left > geo.right() or top > geo.bottom()) else w
        local_h = h / dpr if (left > geo.right() or top > geo.bottom()) else h

        local_x = max(4.0, min(geo.width() - local_w - 4.0, float(local_x)))
        local_y = max(4.0, min(geo.height() - local_h - 4.0, float(local_y)))

        self.setGeometry(geo)
        self._target_rect = QRectF(local_x, local_y, local_w, local_h)
        self._label = (label or "Click here").strip()[:90]
        self._step_text = (step_text or "").strip()[:24]
        self._phase = 0.0

        self.show()
        self.raise_()
        self._anim_timer.start()

        self._hide_timer.stop()
        if duration_s and duration_s > 0:
            self._hide_timer.start(int(max(1.0, float(duration_s)) * 1000))
        self.update()

    def clear_guide(self) -> None:
        self._hide_timer.stop()
        self._anim_timer.stop()
        self._target_rect = None
        self.hide()

    def hideEvent(self, event) -> None:
        self._anim_timer.stop()
        super().hideEvent(event)

    def paintEvent(self, _event) -> None:
        if self._target_rect is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        pulse = 0.5 + 0.5 * math.sin(self._phase)
        pad = 6.0 + 4.0 * pulse
        box = self._target_rect.adjusted(-pad, -pad, pad, pad)

        # Outer soft glow rings
        for extra, alpha in ((12.0, int(38 + 30 * pulse)), (5.0, int(80 + 45 * pulse))):
            glow_col = QColor(self._accent)
            glow_col.setAlpha(alpha)
            p.setPen(QPen(glow_col, 4.0))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(box.adjusted(-extra, -extra, extra, extra), 12.0, 12.0)

        # Primary box border + subtle translucent fill
        fill_col = QColor(self._accent)
        fill_col.setAlpha(int(24 + 18 * pulse))
        p.setBrush(fill_col)
        p.setPen(QPen(self._accent, 2.8))
        p.drawRoundedRect(box, 10.0, 10.0)

        # Bright corner brackets
        b_len = min(18.0, box.width() * 0.3, box.height() * 0.3)
        b_len = max(8.0, b_len)
        white_pen = QPen(QColor(235, 252, 255, 240), 3.2)
        p.setPen(white_pen)
        l, t, r, b = box.left(), box.top(), box.right(), box.bottom()
        for sx, sy, dx, dy in (
            (l, t, 1, 1),
            (r, t, -1, 1),
            (l, b, 1, -1),
            (r, b, -1, -1),
        ):
            p.drawLine(QPointF(sx, sy), QPointF(sx + dx * b_len, sy))
            p.drawLine(QPointF(sx, sy), QPointF(sx, sy + dy * b_len))

        # Callout pill placement (below target unless near bottom edge)
        text = f"{self._step_text}  ·  {self._label}" if self._step_text else self._label
        font = QFont("Segoe UI", 11, QFont.Weight.DemiBold)
        p.setFont(font)
        fm = p.fontMetrics()
        pill_w = min(460.0, fm.horizontalAdvance(text) + 34.0)
        pill_h = 38.0
        gap = 34.0

        place_below = (box.bottom() + gap + pill_h + 12.0) <= self.height()
        pill_x = max(12.0, min(self.width() - pill_w - 12.0, box.center().x() - pill_w / 2.0))
        pill_y = (box.bottom() + gap) if place_below else max(12.0, box.top() - gap - pill_h)
        pill_rect = QRectF(pill_x, pill_y, pill_w, pill_h)

        # Curved directional arrow from pill toward target center
        start_pt = QPointF(pill_rect.center().x(), pill_rect.top() if place_below else pill_rect.bottom())
        end_pt = QPointF(box.center().x(), (box.bottom() + 4.0) if place_below else (box.top() - 4.0))
        ctrl_y = (start_pt.y() + end_pt.y()) / 2.0
        ctrl_pt = QPointF(start_pt.x() + (end_pt.x() - start_pt.x()) * 0.25, ctrl_y)

        arrow_path = QPainterPath()
        arrow_path.moveTo(start_pt)
        arrow_path.quadTo(ctrl_pt, end_pt)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(self._accent, 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(arrow_path)

        # Arrowhead pointing straight at the box edge
        ang = math.atan2(end_pt.y() - ctrl_pt.y(), end_pt.x() - ctrl_pt.x())
        ah = 11.0
        p1 = QPointF(end_pt.x() - ah * math.cos(ang - 0.45), end_pt.y() - ah * math.sin(ang - 0.45))
        p2 = QPointF(end_pt.x() - ah * math.cos(ang + 0.45), end_pt.y() - ah * math.sin(ang + 0.45))
        head = QPainterPath()
        head.moveTo(end_pt)
        head.lineTo(p1)
        head.lineTo(p2)
        head.closeSubpath()
        p.fillPath(head, self._accent)

        # Obsidian glass callout pill
        p.setBrush(QColor(8, 14, 24, 232))
        p.setPen(QPen(self._accent, 1.8))
        p.drawRoundedRect(pill_rect, 19.0, 19.0)

        p.setPen(QColor(238, 250, 255, 255))
        elided = fm.elidedText(text, Qt.TextElideMode.ElideRight, int(pill_w - 28.0))
        p.drawText(pill_rect.adjusted(14.0, 0.0, -14.0, 0.0), Qt.AlignmentFlag.AlignCenter, elided)
        p.end()
