# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# ==============================================================================
# PROJECT J.A.R.V.I.S — AI HAND GESTURE WORKSTATION
# AUTHOR / CREATOR: Soumya Shrichandani
# COPYRIGHT (C) 2026 SOUMYA SHRICHANDANI. ALL RIGHTS RESERVED.
# ==============================================================================

"""
DesktopOverlay — Bulletproof transparent, click-through, full-screen canvas overlay.
Performance & Precision Edition (v3.5):
  • 64-bit-safe Win32 extended styles guarded by platform check.
  • Live screen bounds querying (handles display changes cleanly).
  • Bounded spline stroke management with zero stub gaps.
  • Radial wheel with outer-radius hit testing and dirty-checked redraws.
"""

from __future__ import annotations

import datetime
import math
import os
import sys
import time
import tkinter as tk
from typing import Optional

import pyautogui
from gesture_v3 import config

# ============================================================================
# Win32 constants & 64-bit-safe helpers
# ============================================================================
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080
HWND_TOPMOST = -1
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
TARGET_EX_STYLES = WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW

_IS_WIN32 = sys.platform == "win32"
_USER32 = None
_GET_WIN_LONG = None
_SET_WIN_LONG = None

if _IS_WIN32:
    import ctypes
    from ctypes import wintypes

    _USER32 = ctypes.WinDLL("user32", use_last_error=True)
    _LONG_PTR = ctypes.c_ssize_t

    _USER32.GetParent.argtypes = [wintypes.HWND]
    _USER32.GetParent.restype = wintypes.HWND

    _GET_WIN_LONG = getattr(_USER32, "GetWindowLongPtrW", _USER32.GetWindowLongW)
    _GET_WIN_LONG.argtypes = [wintypes.HWND, ctypes.c_int]
    _GET_WIN_LONG.restype = _LONG_PTR

    _SET_WIN_LONG = getattr(_USER32, "SetWindowLongPtrW", _USER32.SetWindowLongW)
    _SET_WIN_LONG.argtypes = [wintypes.HWND, ctypes.c_int, _LONG_PTR]
    _SET_WIN_LONG.restype = _LONG_PTR

    _USER32.SetWindowPos.argtypes = [
        wintypes.HWND,
        wintypes.HWND,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.UINT,
    ]
    _USER32.SetWindowPos.restype = wintypes.BOOL


def _get_toplevel_hwnd(root: tk.Tk) -> int:
    if not _IS_WIN32 or _USER32 is None:
        return 0
    child = int(root.winfo_id())
    parent = _USER32.GetParent(child)
    return int(parent) if parent else child


def _apply_ex_styles(hwnd: int) -> None:
    if not _IS_WIN32 or not hwnd or _GET_WIN_LONG is None or _SET_WIN_LONG is None or _USER32 is None:
        return
    cur = _GET_WIN_LONG(hwnd, GWL_EXSTYLE)
    _SET_WIN_LONG(hwnd, GWL_EXSTYLE, cur | TARGET_EX_STYLES)
    _USER32.SetWindowPos(
        hwnd,
        HWND_TOPMOST,
        0,
        0,
        0,
        0,
        SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE,
    )


# ============================================================================
# Radial Color Wheel (Outer-Radius Bounded & Dirty-Checked)
# ============================================================================
class RadialColorWheel:
    """
    5-segment holographic colour selector rendered on the Tk canvas.
    """

    COLORS = config.RADIAL_COLORS
    N = len(COLORS)
    RADIUS_OUT = config.RADIAL_OUTER_RADIUS
    RADIUS_IN = config.RADIAL_DEADZONE_RADIUS
    DWELL_TIME = config.RADIAL_DWELL_TIME
    ROT_OFFSET = -90.0

    def __init__(self, canvas: tk.Canvas, screen_w: int, screen_h: int):
        self.canvas = canvas
        self.cx = screen_w // 2
        self.cy = screen_h // 2
        self.visible = False
        self._hovered: Optional[int] = None
        self._dwell_start: Optional[float] = None
        self._aim_x: Optional[int] = None
        self._aim_y: Optional[int] = None
        self._last_drawn_aim: Optional[tuple[int, int]] = None
        self._last_drawn_progress = -1.0

    def set_center(self, screen_w: int, screen_h: int) -> None:
        self.cx = screen_w // 2
        self.cy = screen_h // 2

    def show(self) -> None:
        self.visible = True
        self._hovered = None
        self._dwell_start = None
        self._aim_x = self.cx
        self._aim_y = self.cy
        self._last_drawn_aim = (self.cx, self.cy)
        self._last_drawn_progress = 0.0
        self._draw()

    def hide(self) -> None:
        self.visible = False
        self._erase()
        self._hovered = None
        self._dwell_start = None
        self._last_drawn_aim = None
        self._last_drawn_progress = -1.0

    def update(self, finger_x: int, finger_y: int) -> Optional[str]:
        """Feed fingertip coordinates. Returns hex color string when selection is locked."""
        if not self.visible:
            return None

        fx, fy = int(round(finger_x)), int(round(finger_y))
        aim_changed = (fx, fy) != self._last_drawn_aim
        self._aim_x = fx
        self._aim_y = fy
        seg = self._segment_at(fx, fy)
        now = time.monotonic()

        if seg is None:
            if self._hovered is not None or aim_changed:
                self._hovered = None
                self._dwell_start = None
                self._last_drawn_aim = (fx, fy)
                self._last_drawn_progress = 0.0
                self._draw()
            return None

        if seg != self._hovered:
            self._hovered = seg
            self._dwell_start = now
            self._last_drawn_aim = (fx, fy)
            self._last_drawn_progress = 0.0
            self._draw()
            return None

        if self._dwell_start is None:
            self._dwell_start = now

        elapsed = now - self._dwell_start
        progress = min(1.0, elapsed / self.DWELL_TIME)
        if aim_changed or abs(progress - self._last_drawn_progress) >= 0.03:
            self._last_drawn_aim = (fx, fy)
            self._last_drawn_progress = progress
            self._draw(dwell_progress=progress)

        if elapsed >= self.DWELL_TIME:
            chosen = self.COLORS[seg][0]
            self.hide()
            return chosen

        return None

    def _segment_at(self, x: int, y: int) -> Optional[int]:
        """Hit-test sector bounded by both inner deadzone and outer hover radius."""
        dx = x - self.cx
        dy = y - self.cy
        r = math.hypot(dx, dy)
        if r < self.RADIUS_IN or r > (self.RADIUS_OUT + 14):
            return None
        angle_math = math.degrees(math.atan2(dy, dx))
        angle_aligned = (angle_math - self.ROT_OFFSET + 360.0) % 360.0
        seg_size = 360.0 / self.N
        return int(angle_aligned / seg_size) % self.N

    def _erase(self) -> None:
        self.canvas.delete("radial_wheel")

    def _draw(self, dwell_progress: float = 0.0) -> None:
        self._erase()
        if not self.visible:
            return

        seg_deg = 360.0 / self.N
        self.canvas.create_oval(
            self.cx - (self.RADIUS_OUT + 15),
            self.cy - (self.RADIUS_OUT + 15),
            self.cx + (self.RADIUS_OUT + 15),
            self.cy + (self.RADIUS_OUT + 15),
            fill="#050B14",
            outline="#003344",
            width=3,
            tags="radial_wheel",
        )

        for i, (hex_color, label) in enumerate(self.COLORS):
            start_angle = self.ROT_OFFSET + i * seg_deg
            is_hovered = i == self._hovered
            r_out = self.RADIUS_OUT + (14 if is_hovered else 0)
            r_in = self.RADIUS_IN

            pts = self._arc_polygon(self.cx, self.cy, r_in, r_out, start_angle, seg_deg, steps=28)
            self.canvas.create_polygon(
                pts,
                fill=hex_color,
                outline="#FFFFFF" if is_hovered else "#333333",
                width=3 if is_hovered else 1,
                tags="radial_wheel",
            )

            if is_hovered and dwell_progress > 0.0:
                arc_span = seg_deg * dwell_progress
                arc_pts = self._arc_polygon(self.cx, self.cy, r_out - 8, r_out + 4, start_angle, arc_span, steps=20)
                self.canvas.create_polygon(arc_pts, fill="#FFFFFF", outline="", tags="radial_wheel")

            mid_rad = math.radians(start_angle + seg_deg / 2)
            lx = self.cx + math.cos(mid_rad) * (r_in + (r_out - r_in) * 0.58)
            ly = self.cy + math.sin(mid_rad) * (r_in + (r_out - r_in) * 0.58)
            font_size = 10 if is_hovered else 8
            self.canvas.create_text(
                lx,
                ly,
                text=label.replace(" ", "\n"),
                fill="#FFFFFF" if is_hovered else "#EEEEEE",
                font=("Consolas", font_size, "bold"),
                justify="center",
                tags="radial_wheel",
            )

        self.canvas.create_oval(
            self.cx - self.RADIUS_IN,
            self.cy - self.RADIUS_IN,
            self.cx + self.RADIUS_IN,
            self.cy + self.RADIUS_IN,
            fill="#050B14",
            outline="#00FFFF",
            width=2,
            tags="radial_wheel",
        )
        self.canvas.create_text(
            self.cx,
            self.cy,
            text="POINT TO\nCHOOSE",
            fill="#00FFFF",
            font=("Consolas", 8, "bold"),
            justify="center",
            tags="radial_wheel",
        )

        if self._aim_x is not None and self._aim_y is not None:
            self.canvas.create_line(
                self.cx,
                self.cy,
                self._aim_x,
                self._aim_y,
                fill="#00FFFF",
                width=1,
                dash=(3, 3),
                tags="radial_wheel",
            )
            self.canvas.create_oval(
                self._aim_x - 8,
                self._aim_y - 8,
                self._aim_x + 8,
                self._aim_y + 8,
                fill="#FFFFFF",
                outline="#00FFFF",
                width=2,
                tags="radial_wheel",
            )

    @staticmethod
    def _arc_polygon(
        cx: float,
        cy: float,
        r_in: float,
        r_out: float,
        start_deg: float,
        span_deg: float,
        steps: int = 24,
    ) -> list:
        pts = []
        for k in range(steps + 1):
            a = math.radians(start_deg + span_deg * k / steps)
            pts.append(cx + math.cos(a) * r_out)
            pts.append(cy + math.sin(a) * r_out)
        for k in range(steps, -1, -1):
            a = math.radians(start_deg + span_deg * k / steps)
            pts.append(cx + math.cos(a) * r_in)
            pts.append(cy + math.sin(a) * r_in)
        return pts


# ============================================================================
# Desktop Overlay (Spline Drawing Engine)
# ============================================================================
class DesktopOverlay:
    """
    Transparent, click-through, full-screen desktop drawing overlay with spline curves
    and reticle feedback.
    """

    _RETICLE_INNER = 6
    _RETICLE_OUTER = 18
    _RETICLE_GAP = 5
    _RETICLE_ARM = 14
    _MAX_STROKE_ITEMS = 600

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Jarvis_Gesture_Overlay")
        self.root.overrideredirect(True)

        self.width, self.height = config.get_screen_size()
        self.root.geometry(f"{self.width}x{self.height}+0+0")

        self.bg_color = config.OVERLAY_BG
        self.root.config(bg=self.bg_color)

        self.canvas = tk.Canvas(
            self.root,
            width=self.width,
            height=self.height,
            bg=self.bg_color,
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack(fill="both", expand=True)

        self.root.update_idletasks()
        if _IS_WIN32:
            try:
                hwnd = _get_toplevel_hwnd(self.root)
                _apply_ex_styles(hwnd)
            except Exception as e:
                print(f"[DesktopOverlay] Pre-show style warning: {e}")

            try:
                self.root.wm_attributes("-transparentcolor", self.bg_color)
            except tk.TclError as e:
                print(f"[DesktopOverlay] Transparent color warning: {e}")
        self.root.wm_attributes("-topmost", True)
        self.root.wm_attributes("-alpha", 1.0)

        self.is_visible = False
        self.root.withdraw()

        # Continuous spline stroke tracking
        self.current_stroke_id: Optional[int] = None
        self.current_stroke_pts: list = []
        self._stroke_ids: list[int] = []
        self.xp: Optional[float] = None
        self.yp: Optional[float] = None
        self.draw_color = config.COLOR_DRAW_LINE

        # HUD pill state (dirty-tracked to eliminate redundant canvas redraws)
        self.pill_text = ""
        self.pill_expiry = 0.0
        self.pill_color = config.COLOR_DRAW_LINE
        self._pill_progress: Optional[float] = None
        self._pill_dirty = False
        self._pill_drawn = False

        # Radial wheel
        self.radial_wheel = RadialColorWheel(self.canvas, self.width, self.height)

        # Save directory
        self.drawings_dir = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "..", config.DRAWINGS_DIR)
        )

    def _sync_screen_bounds(self) -> None:
        w, h = config.get_screen_size()
        if w != self.width or h != self.height:
            self.width, self.height = w, h
            self.root.geometry(f"{self.width}x{self.height}+0+0")
            self.canvas.config(width=self.width, height=self.height)
            self.radial_wheel.set_center(self.width, self.height)

    # ======================================================================
    # Visibility
    # ======================================================================

    def show(self) -> None:
        if not self.is_visible:
            self._sync_screen_bounds()
            self.root.deiconify()
            self.root.update_idletasks()
            self.root.update()
            if _IS_WIN32:
                try:
                    hwnd = _get_toplevel_hwnd(self.root)
                    _apply_ex_styles(hwnd)
                except Exception as e:
                    print(f"[DesktopOverlay] show() style warning: {e}")
                try:
                    self.root.wm_attributes("-transparentcolor", self.bg_color)
                except tk.TclError as e:
                    print(f"[DesktopOverlay] Transparent color warning: {e}")
            self.root.wm_attributes("-topmost", True)
            self.root.wm_attributes("-alpha", 1.0)
            self.root.update_idletasks()
            self.is_visible = True

    def hide(self) -> None:
        if self.is_visible:
            self.lift_pen()
            self.hide_reticles()
            self.radial_wheel.hide()
            self.root.withdraw()
            self.is_visible = False

    # ======================================================================
    # Radial Wheel & Direct Color Control
    # ======================================================================

    def open_radial_wheel(self) -> None:
        if not self.radial_wheel.visible:
            self.radial_wheel.show()

    def close_radial_wheel(self) -> None:
        if self.radial_wheel.visible:
            self.radial_wheel.hide()

    def update_radial_wheel(self, finger_x: int, finger_y: int) -> bool:
        chosen = self.radial_wheel.update(finger_x, finger_y)
        if chosen is not None:
            self.draw_color = chosen
            label = next((lbl for col, lbl in config.RADIAL_COLORS if col == chosen), chosen)
            self.show_pill(f"COLOR LOCKED — {label}", color=chosen, duration=2.0)
            return True
        return False

    def set_active_color(self, hex_color: str, label: Optional[str] = None) -> None:
        self.draw_color = hex_color
        if label is None:
            label = next((lbl for col, lbl in config.RADIAL_COLORS if col == hex_color), hex_color)
        self.show_pill(f"COLOR: {label}", color=hex_color, duration=1.5)

    @property
    def radial_active(self) -> bool:
        return self.radial_wheel.visible

    # ======================================================================
    # Drawing Engine (Bounded Spline Curves)
    # ======================================================================

    def _draw_reticle(self, screen_x: int, screen_y: int, mode: str = "draw") -> None:
        x, y = screen_x, screen_y
        tag = "reticle"
        dc = self.draw_color

        if mode == "draw":
            ro, ri = self._RETICLE_OUTER, self._RETICLE_INNER
            self.canvas.create_oval(x - ro, y - ro, x + ro, y + ro, outline=dc, width=2, tags=tag)
            self.canvas.create_oval(x - ri, y - ri, x + ri, y + ri, fill=dc, outline="#FFFFFF", width=1, tags=tag)
            gap, arm = self._RETICLE_GAP, self._RETICLE_ARM + ro
            self.canvas.create_line(x - arm, y, x - gap, y, fill=dc, width=1, tags=tag)
            self.canvas.create_line(x + gap, y, x + arm, y, fill=dc, width=1, tags=tag)
            self.canvas.create_line(x, y - arm, x, y - gap, fill=dc, width=1, tags=tag)
            self.canvas.create_line(x, y + gap, x, y + arm, fill=dc, width=1, tags=tag)
        elif mode == "hover":
            ro = self._RETICLE_OUTER
            ri = ro - 7
            self.canvas.create_oval(x - ro, y - ro, x + ro, y + ro, outline=dc, width=2, tags=tag)
            self.canvas.create_oval(x - ri, y - ri, x + ri, y + ri, outline="#FFFFFF", width=1, tags=tag)
            gap, arm = self._RETICLE_GAP, self._RETICLE_ARM + ro
            self.canvas.create_line(x - arm, y, x - gap, y, fill="#FFD700", width=1, tags=tag)
            self.canvas.create_line(x + gap, y, x + arm, y, fill="#FFD700", width=1, tags=tag)
            self.canvas.create_line(x, y - arm, x, y - gap, fill="#FFD700", width=1, tags=tag)
            self.canvas.create_line(x, y + gap, x, y + arm, fill="#FFD700", width=1, tags=tag)
        elif mode == "erase":
            er = config.ERASER_RADIUS
            self.canvas.create_oval(x - er, y - er, x + er, y + er, outline="#C8C8C8", width=2, dash=(5, 4), tags=tag)
            self.canvas.create_line(x - 6, y, x + 6, y, fill="#FF4444", width=2, tags=tag)
            self.canvas.create_line(x, y - 6, x, y + 6, fill="#FF4444", width=2, tags=tag)

    def _register_stroke_id(self, item_id: int) -> None:
        self._stroke_ids.append(item_id)
        while len(self._stroke_ids) > self._MAX_STROKE_ITEMS:
            old_id = self._stroke_ids.pop(0)
            self.canvas.delete(old_id)

    def draw_stroke(self, screen_x: int, screen_y: int) -> None:
        """Continuous multi-point spline stroke rendering without stub gaps."""
        self.canvas.delete("reticle")
        self.canvas.delete("eraser_ring")

        if self.xp is None or self.yp is None:
            self.xp = screen_x
            self.yp = screen_y
            self.current_stroke_pts = [screen_x, screen_y]
            self.current_stroke_id = None
        else:
            dist = math.hypot(screen_x - self.xp, screen_y - self.yp)
            if dist >= 2.0:
                self.current_stroke_pts.extend([screen_x, screen_y])
                if self.current_stroke_id is None:
                    self.current_stroke_id = self.canvas.create_line(
                        *self.current_stroke_pts,
                        fill=self.draw_color,
                        width=config.LINE_WIDTH,
                        capstyle=tk.ROUND,
                        joinstyle=tk.ROUND,
                        smooth=True,
                        splinesteps=12,
                        tags="drawing",
                    )
                    self._register_stroke_id(self.current_stroke_id)
                else:
                    self.canvas.coords(self.current_stroke_id, *self.current_stroke_pts)

                self.xp = screen_x
                self.yp = screen_y

                # Bounded spline chunking keeps each curve lightweight without adding artificial stub offsets.
                if len(self.current_stroke_pts) >= 16:
                    self.current_stroke_pts = [self.xp, self.yp]
                    self.current_stroke_id = None

        self._draw_reticle(screen_x, screen_y, mode="draw")

    def lift_pen(self) -> None:
        self.current_stroke_id = None
        self.current_stroke_pts = []
        self.xp = None
        self.yp = None

    def hover_reticle(self, screen_x: int, screen_y: int) -> None:
        self.lift_pen()
        self.canvas.delete("reticle")
        self.canvas.delete("eraser_ring")
        self._draw_reticle(screen_x, screen_y, mode="hover")

    def erase_at(self, screen_x: int, screen_y: int, radius: int = config.ERASER_RADIUS) -> None:
        self.lift_pen()
        self.canvas.delete("reticle")
        self.canvas.delete("eraser_ring")

        x1, y1 = screen_x - radius, screen_y - radius
        x2, y2 = screen_x + radius, screen_y + radius
        removed: set[int] = set()
        for item in self.canvas.find_overlapping(x1, y1, x2, y2):
            if "drawing" in self.canvas.gettags(item):
                self.canvas.delete(item)
                removed.add(item)
        if removed:
            self._stroke_ids = [sid for sid in self._stroke_ids if sid not in removed]

        self._draw_reticle(screen_x, screen_y, mode="erase")

    def draw_normalized_strokes(
        self,
        strokes: list[dict],
        animate: bool = True,
        label: str = "",
    ) -> int:
        """
        Renders normalized [0..1000] vector strokes onto the transparent desktop overlay.
        All items carry tags='drawing' and are tracked in _stroke_ids so the hand-gesture
        eraser and fist-clear work seamlessly on JARVIS-drawn artwork.
        """
        self._sync_screen_bounds()
        self.lift_pen()
        self.hide_reticles()
        if not strokes:
            return 0

        drawn = 0
        total_pts = sum(len(s.get("points") or []) for s in strokes if isinstance(s, dict))
        max_anim_budget = 0.85
        step_delay = min(0.008, max_anim_budget / max(1, total_pts)) if animate else 0.0

        # Uniform 1:1 centered square projection keeps circles, hexagons, benzene rings,
        # squares, and stars geometrically accurate on 16:9 / 16:10 / ultrawide monitors.
        side = min(self.width, self.height) * 0.80
        offset_x = (self.width - side) / 2.0
        offset_y = (self.height - side) / 2.0

        for stroke in strokes[:30]:
            if not isinstance(stroke, dict):
                continue
            raw_pts = stroke.get("points") or []
            if len(raw_pts) < 2:
                continue
            color = str(stroke.get("color") or self.draw_color or config.COLOR_DRAW_LINE)
            if not (color.startswith("#") and len(color) == 7):
                color = self.draw_color or config.COLOR_DRAW_LINE
            try:
                width = max(2, min(14, int(stroke.get("width") or config.LINE_WIDTH)))
            except (TypeError, ValueError):
                width = config.LINE_WIDTH
            use_smooth = bool(stroke.get("smooth", False))

            screen_pts: list[float] = []
            for pt in raw_pts[:80]:
                if not isinstance(pt, (list, tuple)) or len(pt) < 2:
                    continue
                try:
                    nx = max(0.0, min(1000.0, float(pt[0])))
                    ny = max(0.0, min(1000.0, float(pt[1])))
                except (TypeError, ValueError):
                    continue
                screen_pts.extend([offset_x + (nx / 1000.0) * side, offset_y + (ny / 1000.0) * side])

            if len(screen_pts) < 4:
                continue

            line_kwargs: dict = {
                "fill": color,
                "width": width,
                "capstyle": tk.ROUND,
                "joinstyle": tk.ROUND,
                "smooth": use_smooth,
                "tags": "drawing",
            }
            if use_smooth:
                line_kwargs["splinesteps"] = 12

            if animate and step_delay > 0.0:
                prog_pts = screen_pts[:4]
                item_id = self.canvas.create_line(*prog_pts, **line_kwargs)
                self._register_stroke_id(item_id)
                for idx in range(4, len(screen_pts), 2):
                    prog_pts.extend(screen_pts[idx:idx + 2])
                    self.canvas.coords(item_id, *prog_pts)
                    try:
                        self.root.update_idletasks()
                        self.root.update()
                    except tk.TclError:
                        return drawn
                    time.sleep(step_delay)
            else:
                item_id = self.canvas.create_line(*screen_pts, **line_kwargs)
                self._register_stroke_id(item_id)
            drawn += 1

        if drawn:
            pill_msg = f"DRAWN: {label.upper()[:28]}" if label else f"SKETCHED ({drawn} STROKES)"
            self.show_pill(pill_msg, color=self.draw_color, duration=2.2)
            try:
                self.root.update_idletasks()
                self.root.update()
            except tk.TclError:
                pass
        return drawn

    def clear_canvas(self) -> None:
        self.lift_pen()
        self.canvas.delete("drawing")
        self.canvas.delete("reticle")
        self.canvas.delete("eraser_ring")
        self._stroke_ids.clear()
        self.show_pill("CANVAS PURGED", color="#FF4444", duration=2.0)

    def hide_reticles(self) -> None:
        self.canvas.delete("reticle")
        self.canvas.delete("eraser_ring")

    # ======================================================================
    # Save Action
    # ======================================================================

    def save_artwork(self) -> Optional[str]:
        try:
            os.makedirs(self.drawings_dir, exist_ok=True)
            ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"gesture_canvas_{ts}.png"
            filepath = os.path.join(self.drawings_dir, filename)
            pyautogui.screenshot().save(filepath)
            self.show_pill("SCREENSHOT SAVED", color="#00FF88", duration=2.0)
            print(f"[DesktopOverlay] Saved: {filepath}")
            return filepath
        except Exception as e:
            self.show_pill("SAVE ERROR", color="#FF4444", duration=2.0)
            print(f"[DesktopOverlay] Save error: {e}")
            return None

    # ======================================================================
    # HUD Pill (Dirty-Tracked)
    # ======================================================================

    def show_pill(self, text: str, color: str = config.COLOR_DRAW_LINE, duration: float = 1.5) -> None:
        self.pill_text = text
        self.pill_color = color
        self.pill_expiry = time.monotonic() + duration
        self._pill_progress = None
        self._pill_dirty = True
        self._render_hud_pill()

    def update_pill_hold(self, progress: float) -> None:
        if progress > 0.0:
            pct = int(progress * 100)
            new_text = f"OVERLAY: TOGGLING... ({pct}%)"
            new_color = "#FFD700" if pct < 80 else config.COLOR_DRAW_LINE
            if (
                new_text != self.pill_text
                or new_color != self.pill_color
                or self._pill_progress is None
                or abs(progress - self._pill_progress) >= 0.03
            ):
                self.pill_text = new_text
                self.pill_color = new_color
                self._pill_progress = progress
                self._pill_dirty = True
            self.pill_expiry = time.monotonic() + 0.3
            self._render_hud_pill()

    def _render_hud_pill(self) -> None:
        now = time.monotonic()
        expired = not self.pill_text or now > self.pill_expiry
        if expired:
            if self._pill_drawn:
                self.canvas.delete("hud_pill")
                self._pill_drawn = False
                self._pill_dirty = False
                self.pill_text = ""
                self._pill_progress = None
            return
        if not self._pill_dirty and self._pill_drawn:
            return

        self.canvas.delete("hud_pill")
        pill_w = max(260, len(self.pill_text) * 11 + 40)
        pill_h = 34
        cx = self.width // 2
        cy = 28
        x1, y1 = cx - pill_w // 2, cy - pill_h // 2
        x2, y2 = cx + pill_w // 2, cy + pill_h // 2
        self.canvas.create_rectangle(
            x1, y1, x2, y2, fill="#050B14", outline=self.pill_color, width=2, tags="hud_pill"
        )
        dot_x = x1 + 18
        self.canvas.create_oval(
            dot_x - 4, cy - 4, dot_x + 4, cy + 4, fill=self.pill_color, outline="#FFFFFF", width=1, tags="hud_pill"
        )
        self.canvas.create_text(
            cx + 8, cy, text=self.pill_text, fill="#FFFFFF", font=("Consolas", 11, "bold"), tags="hud_pill"
        )
        if self._pill_progress is not None and self._pill_progress > 0.0:
            prog_w = int((x2 - x1) * self._pill_progress)
            self.canvas.create_line(x1, y2 - 2, x1 + prog_w, y2 - 2, fill=self.pill_color, width=3, tags="hud_pill")

        self._pill_drawn = True
        self._pill_dirty = False

    # ======================================================================
    # Main-loop pump & cleanup
    # ======================================================================

    def update(self) -> None:
        try:
            if self.is_visible:
                self._render_hud_pill()
            self.root.update_idletasks()
            self.root.update()
        except tk.TclError:
            pass

    def destroy(self) -> None:
        try:
            self.root.destroy()
        except tk.TclError:
            pass
        except Exception as exc:
            print(f"[DesktopOverlay] Destroy warning: {exc}")
