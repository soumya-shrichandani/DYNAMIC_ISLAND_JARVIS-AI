"""
JARVIS - Floating Obsidian Glass Image & Structure Popup (PyQt6, Zero Disk Writes)
Displays streamed web images (molecular structures, study diagrams, or any photo)
inside a sleek, draggable, resizable, theme-synced JARVIS glass card.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import threading
from typing import Dict, List, Optional

from PyQt6.QtCore import QPoint, Qt, pyqtSignal, pyqtSlot
from PyQt6.QtGui import (
    QColor,
    QFont,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QWheelEvent,
)
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizeGrip,
    QVBoxLayout,
    QWidget,
)

from gui.theme_engine import get_current_theme, parse_color


def _has_transparency(img: QImage) -> bool:
    """True if the image contains meaningful alpha pixels (e.g. PNG chemistry diagrams)."""
    if img.isNull() or not img.hasAlphaChannel():
        return False
    sample = img.scaled(48, 48, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation)
    sample = sample.convertToFormat(QImage.Format.Format_RGBA8888)
    for y in range(0, sample.height(), 2):
        for x in range(0, sample.width(), 2):
            if sample.pixelColor(x, y).alpha() < 200:
                return True
    return False


class ImagePopup(QWidget):
    """Sleek floating JARVIS glass card rendering streamed in-memory image bytes."""

    _sig_loaded = pyqtSignal(int, int, object, str)  # (session_id, idx, bytes|None, err)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle("J.A.R.V.I.S. • Visual Reference")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMinimumSize(320, 260)
        self.resize(470, 400)

        self._accent = QColor("#00f3ff")
        self._bg_rgb = (8, 12, 20)
        self._drag_pos: Optional[QPoint] = None
        self._session_id = 0
        self._candidates: List[Dict[str, str]] = []
        self._idx = 0
        self._mem_cache: Dict[int, bytes] = {}
        self._base_pixmap: Optional[QPixmap] = None
        self._transparent_img = False
        self._zoom = 1.0
        self._positioned_once = False

        self._build_ui()
        self._sig_loaded.connect(self._on_bytes_loaded)

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 10, 12, 10)
        outer.setSpacing(8)

        # Header bar
        hdr = QHBoxLayout()
        hdr.setSpacing(7)

        self._dot = QLabel("●")
        self._dot.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        hdr.addWidget(self._dot)

        self._lbl_title = QLabel("Visual Reference")
        self._lbl_title.setFont(QFont("Segoe UI", 10, QFont.Weight.DemiBold))
        self._lbl_title.setStyleSheet("color: #f4f7fb; background: transparent;")
        hdr.addWidget(self._lbl_title, 1)

        self._lbl_counter = QLabel("")
        self._lbl_counter.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        self._lbl_counter.setStyleSheet("color: #94a3b8; background: transparent;")
        hdr.addWidget(self._lbl_counter)

        self._btn_prev = self._mk_btn("◀", "Previous image")
        self._btn_next = self._mk_btn("▶", "Next image")
        self._btn_zoom_out = self._mk_btn("−", "Zoom out")
        self._btn_zoom_in = self._mk_btn("+", "Zoom in")
        self._btn_close = self._mk_btn("✕", "Close (Esc)", danger=True)

        self._btn_prev.clicked.connect(lambda: self._step_index(-1))
        self._btn_next.clicked.connect(lambda: self._step_index(1))
        self._btn_zoom_out.clicked.connect(lambda: self._set_zoom(self._zoom - 0.15))
        self._btn_zoom_in.clicked.connect(lambda: self._set_zoom(self._zoom + 0.15))
        self._btn_close.clicked.connect(self.hide_popup)

        for b in (self._btn_prev, self._btn_next, self._btn_zoom_out, self._btn_zoom_in, self._btn_close):
            hdr.addWidget(b)
        outer.addLayout(hdr)

        # Image viewport card
        self._frame = QFrame()
        self._frame.setObjectName("imgFrame")
        frame_lay = QVBoxLayout(self._frame)
        frame_lay.setContentsMargins(8, 8, 8, 8)
        self._lbl_img = QLabel("Loading…")
        self._lbl_img.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_img.setFont(QFont("Segoe UI", 9))
        self._lbl_img.setStyleSheet("color: #94a3b8; background: transparent;")
        self._lbl_img.setScaledContents(False)
        frame_lay.addWidget(self._lbl_img, 1)
        outer.addWidget(self._frame, 1)

        # Footer (source badge + subtle resize grip)
        ftr = QHBoxLayout()
        ftr.setSpacing(6)
        self._lbl_source = QLabel("WEB")
        self._lbl_source.setFont(QFont("Consolas", 8))
        self._lbl_source.setStyleSheet("color: #7dd3fc; background: transparent;")
        ftr.addWidget(self._lbl_source, 1)

        hint = QLabel("Drag to move • Scroll to zoom • Esc to close")
        hint.setFont(QFont("Segoe UI", 7))
        hint.setStyleSheet("color: rgba(148,163,184,180); background: transparent;")
        ftr.addWidget(hint)

        grip = QSizeGrip(self)
        grip.setFixedSize(14, 14)
        grip.setStyleSheet("background: transparent;")
        ftr.addWidget(grip)
        outer.addLayout(ftr)

    def _mk_btn(self, text: str, tip: str, danger: bool = False) -> QPushButton:
        btn = QPushButton(text)
        btn.setFixedSize(24, 24)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setToolTip(tip)
        hover_bg = "rgba(239,68,68,180)" if danger else "rgba(255,255,255,36)"
        btn.setStyleSheet(
            f"QPushButton {{ color: #e2e8f0; background: rgba(255,255,255,14); "
            f"border: 1px solid rgba(255,255,255,28); border-radius: 7px; font-size: 10px; }}"
            f"QPushButton:hover {{ background: {hover_bg}; color: #ffffff; }}"
        )
        return btn

    def _apply_theme(self) -> None:
        theme = get_current_theme()
        self._accent = parse_color(theme.get("primary", "#00f3ff"), QColor("#00f3ff"))
        bg_col = parse_color(theme.get("bg_dark", "#080c14"), QColor("#080c14"))
        self._bg_rgb = (bg_col.red(), bg_col.green(), bg_col.blue())
        self._dot.setStyleSheet(f"color: {self._accent.name()}; background: transparent;")
        self._lbl_source.setStyleSheet(f"color: {self._accent.name()}; background: transparent;")

    def _update_card_surface(self) -> None:
        if self._transparent_img:
            # Crisp light card makes black bonds/lone pairs on transparent PNG diagrams pop.
            self._frame.setStyleSheet(
                "QFrame#imgFrame { background: rgba(248, 250, 252, 245); border-radius: 12px; border: 1px solid rgba(255,255,255,40); }"
            )
        else:
            self._frame.setStyleSheet(
                "QFrame#imgFrame { background: rgba(15, 23, 42, 160); border-radius: 12px; border: 1px solid rgba(255,255,255,22); }"
            )

    def _position_default(self) -> None:
        if self._positioned_once:
            return
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        x = geo.right() - self.width() - 28
        y = geo.top() + 72
        self.move(max(geo.left() + 12, x), max(geo.top() + 12, y))
        self._positioned_once = True

    @pyqtSlot(str, bytes, object, int)
    def show_streamed_image(
        self,
        title: str,
        image_bytes: bytes,
        candidates: object = None,
        start_idx: int = 0,
    ) -> None:
        """Displays streamed in-memory image bytes immediately (zero disk reads/writes)."""
        self._apply_theme()
        self._session_id += 1
        self._candidates = list(candidates) if isinstance(candidates, list) else []
        self._idx = max(0, int(start_idx or 0))
        self._mem_cache = {self._idx: image_bytes} if image_bytes else {}
        self._zoom = 1.0

        clean_title = (title or "Visual Reference").strip()
        self._lbl_title.setText(clean_title[:42] + ("…" if len(clean_title) > 42 else ""))
        self._update_nav_meta()
        self._render_bytes(image_bytes)
        self._position_default()
        self.show()
        self.raise_()
        self.update()

    def _update_nav_meta(self) -> None:
        total = len(self._candidates)
        if total > 1:
            self._lbl_counter.setText(f"{self._idx + 1}/{total}")
            self._btn_prev.setEnabled(True)
            self._btn_next.setEnabled(True)
        else:
            self._lbl_counter.setText("")
            self._btn_prev.setEnabled(False)
            self._btn_next.setEnabled(False)
        if 0 <= self._idx < total:
            src = str(self._candidates[self._idx].get("source") or "web").upper()
            self._lbl_source.setText(f"WEB • {src}")
        else:
            self._lbl_source.setText("WEB")

    def _render_bytes(self, raw_bytes: bytes) -> bool:
        img = QImage()
        if not raw_bytes or not img.loadFromData(raw_bytes):
            self._base_pixmap = None
            self._lbl_img.setPixmap(QPixmap())
            self._lbl_img.setText("Couldn't decode this image — press ▶ for next.")
            return False
        self._transparent_img = _has_transparency(img)
        self._update_card_surface()
        self._base_pixmap = QPixmap.fromImage(img)
        self._lbl_img.setText("")
        self._apply_pixmap_scale()
        return True

    def _apply_pixmap_scale(self) -> None:
        if self._base_pixmap is None or self._base_pixmap.isNull():
            return
        avail = self._lbl_img.size()
        tw = max(80, int(avail.width() * self._zoom))
        th = max(80, int(avail.height() * self._zoom))
        scaled = self._base_pixmap.scaled(
            tw,
            th,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._lbl_img.setPixmap(scaled)

    def _set_zoom(self, value: float) -> None:
        self._zoom = max(0.5, min(2.8, float(value)))
        self._apply_pixmap_scale()

    def _step_index(self, delta: int) -> None:
        total = len(self._candidates)
        if total <= 1:
            return
        new_idx = (self._idx + delta) % total
        self._idx = new_idx
        self._zoom = 1.0
        self._update_nav_meta()

        cached = self._mem_cache.get(new_idx)
        if cached:
            self._render_bytes(cached)
            return

        url = str(self._candidates[new_idx].get("url") or "")
        sid = self._session_id
        self._lbl_img.setPixmap(QPixmap())
        self._lbl_img.setText("Loading next image…")

        def _fetch():
            from actions.image_popup import stream_image_bytes
            data, err = stream_image_bytes(url, timeout_s=7.0)
            self._sig_loaded.emit(sid, new_idx, data, err)

        threading.Thread(target=_fetch, daemon=True, name="JarvisImgStream").start()

    @pyqtSlot(int, int, object, str)
    def _on_bytes_loaded(self, sid: int, idx: int, data: object, err: str) -> None:
        if sid != self._session_id or idx != self._idx:
            return
        if isinstance(data, (bytes, bytearray)) and data:
            raw = bytes(data)
            self._mem_cache[idx] = raw
            self._render_bytes(raw)
        else:
            self._lbl_img.setPixmap(QPixmap())
            self._lbl_img.setText(f"Host blocked image ({err[:45]}) — press ▶ for next.")

    @pyqtSlot()
    def hide_popup(self) -> None:
        self._session_id += 1
        self._mem_cache.clear()
        self._base_pixmap = None
        self.hide()

    # ── Events & Obsidian Glass Rendering ──────────────────────────────────────
    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._apply_pixmap_scale()

    def wheelEvent(self, event: QWheelEvent) -> None:
        delta = event.angleDelta().y()
        if delta != 0:
            self._set_zoom(self._zoom + (0.12 if delta > 0 else -0.12))
            event.accept()
            return
        super().wheelEvent(event)

    def keyPressEvent(self, event) -> None:
        k = event.key()
        if k == Qt.Key.Key_Escape:
            self.hide_popup()
        elif k == Qt.Key.Key_Right:
            self._step_index(1)
        elif k == Qt.Key.Key_Left:
            self._step_index(-1)
        else:
            super().keyPressEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect().adjusted(2, 2, -2, -2)
        path = QPainterPath()
        path.addRoundedRect(float(r.x()), float(r.y()), float(r.width()), float(r.height()), 18.0, 18.0)

        # Obsidian translucent glass fill
        br, bg, bb = self._bg_rgb
        p.fillPath(path, QColor(br, bg, bb, 232))

        # Soft outer theme glow + crisp inner rim
        glow = QColor(self._accent)
        glow.setAlpha(65)
        p.setPen(QPen(glow, 3.0))
        p.drawPath(path)

        rim = QColor(self._accent)
        rim.setAlpha(185)
        p.setPen(QPen(rim, 1.3))
        p.drawPath(path)
