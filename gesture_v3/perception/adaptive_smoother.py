# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# ==============================================================================
# PROJECT J.A.R.V.I.S — AI HAND GESTURE WORKSTATION
# AUTHOR / CREATOR: Soumya Shrichandani
# COPYRIGHT (C) 2026 SOUMYA SHRICHANDANI. ALL RIGHTS RESERVED.
# ==============================================================================

from __future__ import annotations

import math
from typing import Optional, Tuple
from gesture_v3 import config


class AdaptiveSmoother:
    """
    Velocity-Adaptive Smoother with Micro-Deadzone and optional dt-aware scaling.
    Provides stability during precision pointing/handwriting and low latency during fast strokes.
    """

    def __init__(
        self,
        deadzone: float = config.MICRO_DEADZONE_PIXELS,
        base_alpha: float = config.SMOOTHER_BASE_ALPHA,
        fast_alpha: float = config.SMOOTHER_FAST_ALPHA,
    ):
        self.deadzone = float(deadzone)
        self.base_alpha = float(base_alpha)
        self.fast_alpha = float(fast_alpha)
        self.prev_x: Optional[float] = None
        self.prev_y: Optional[float] = None

    def reset(self) -> None:
        """Reset filter history (e.g. on hand loss or new stroke)."""
        self.prev_x = None
        self.prev_y = None

    def update(self, target_x: float, target_y: float, dt: Optional[float] = None) -> Tuple[int, int]:
        """
        Filter incoming screen coordinates.
        :return: (smoothed_x, smoothed_y) consistently rounded as integers
        """
        if self.prev_x is None or self.prev_y is None:
            self.prev_x = float(target_x)
            self.prev_y = float(target_y)
            return int(round(self.prev_x)), int(round(self.prev_y))

        dx = target_x - self.prev_x
        dy = target_y - self.prev_y
        dist = math.hypot(dx, dy)

        if dist <= self.deadzone:
            return int(round(self.prev_x)), int(round(self.prev_y))

        speed_factor = min(1.0, max(0.0, (dist - self.deadzone) / 45.0))
        alpha = self.base_alpha + speed_factor * (self.fast_alpha - self.base_alpha)
        if dt is not None and dt > 0.0:
            dt_safe = max(1e-3, min(0.1, float(dt)))
            alpha = 1.0 - (1.0 - alpha) ** (dt_safe * config.TARGET_FPS)

        smooth_x = alpha * target_x + (1.0 - alpha) * self.prev_x
        smooth_y = alpha * target_y + (1.0 - alpha) * self.prev_y

        self.prev_x = smooth_x
        self.prev_y = smooth_y
        return int(round(smooth_x)), int(round(smooth_y))
