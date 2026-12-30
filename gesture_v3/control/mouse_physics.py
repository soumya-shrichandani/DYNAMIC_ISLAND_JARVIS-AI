# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# ==============================================================================
# PROJECT J.A.R.V.I.S — AI HAND GESTURE WORKSTATION
# AUTHOR / CREATOR: Soumya Shrichandani
# COPYRIGHT (C) 2026 SOUMYA SHRICHANDANI. ALL RIGHTS RESERVED.
# ==============================================================================

from __future__ import annotations

import math
import pyautogui
from gesture_v3 import config

# Keep PyAutoGUI corner failsafe active so users can abort runaway cursor motion immediately.
pyautogui.FAILSAFE = True


class PhysicsCursor:
    """
    Control Layer V6 (Air Mouse).
    Input: Relative Delta (dx, dy) and frame delta time dt (seconds)
    Output: Relative Mouse Movement
    """

    def __init__(self):
        self.prev_dx = 0.0
        self.prev_dy = 0.0
        self.remainder_x = 0.0
        self.remainder_y = 0.0

    def reset(self) -> None:
        """Clears residual velocity and sub-pixel accumulation."""
        self.prev_dx = 0.0
        self.prev_dy = 0.0
        self.remainder_x = 0.0
        self.remainder_y = 0.0

    def update_relative(self, dx: float, dy: float, dt: float) -> None:
        """Process relative movement with frame-rate-independent smoothing and gain."""
        dt_safe = max(1e-3, min(0.1, float(dt) if dt and dt > 0 else (1.0 / config.TARGET_FPS)))

        # 1. Dead Zone — clear stale momentum/remainders when hand rests still
        mag = math.hypot(dx, dy)
        if mag < config.DEAD_ZONE:
            self.reset()
            return

        # 2. Frame-rate-independent EMA smoothing (referenced to TARGET_FPS)
        base_alpha = 1.0 - config.DELTA_SMOOTHING
        fps_scale = dt_safe * config.TARGET_FPS
        alpha = 1.0 - (1.0 - base_alpha) ** fps_scale
        dx_s = alpha * dx + (1.0 - alpha) * self.prev_dx
        dy_s = alpha * dy + (1.0 - alpha) * self.prev_dy

        self.prev_dx = dx_s
        self.prev_dy = dy_s

        # 3. Velocity-based Acceleration (normalized per frame at TARGET_FPS)
        norm_speed = (mag / dt_safe) / config.TARGET_FPS
        gain = config.BASE_SENSITIVITY * (1.0 + config.ACCELERATION_FACTOR * norm_speed)
        gain = min(gain, config.MAX_SENSITIVITY)

        screen_w, screen_h = config.get_screen_size()
        move_x = dx_s * screen_w * gain
        move_y = dy_s * screen_h * gain

        # Accumulate sub-pixel deltas
        self.remainder_x += move_x
        self.remainder_y += move_y

        int_move_x = int(self.remainder_x)
        int_move_y = int(self.remainder_y)

        if int_move_x != 0 or int_move_y != 0:
            pyautogui.move(int_move_x, int_move_y, _pause=False)
            self.remainder_x -= int_move_x
            self.remainder_y -= int_move_y
