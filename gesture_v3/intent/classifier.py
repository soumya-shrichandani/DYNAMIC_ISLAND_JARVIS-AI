# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# ==============================================================================
# PROJECT J.A.R.V.I.S — AI HAND GESTURE WORKSTATION
# AUTHOR / CREATOR: Soumya Shrichandani
# COPYRIGHT (C) 2026 SOUMYA SHRICHANDANI. ALL RIGHTS RESERVED.
# ==============================================================================

from __future__ import annotations

import math
import time
from gesture_v3 import config


class GestureClassifier:
    """
    High-Precision Intent Engine V3.5 (Scale-Invariant, Hysteresis-Gated, Monotonic).
    States: IDLE, MOVE, CLICK_LEFT, CLICK_RIGHT, SCROLL, FIST
    Draw-mode meta flags: is_toggle, is_draw, is_hover, is_eraser, is_fist, is_call_sign, is_thumbs_up
    """

    NOMINAL_PALM_SIZE = 0.22

    def __init__(self):
        self.state = "IDLE"
        self.pinch_confidence = 0.0
        self.pinch_type = None
        self.last_update = time.monotonic()
        self.prev_wrist = None
        self.draw_hysteresis = 0

    def process(self, landmarks):
        if not landmarks:
            self.state = "IDLE"
            self.pinch_confidence = 0.0
            self.pinch_type = None
            self.prev_wrist = None
            self.draw_hysteresis = 0
            self.last_update = time.monotonic()
            return self.state, {"confidence": 0.0}

        # ------------------------------------------------------------------ #
        # 1. Landmarks, Palm-Size Scale & Pinch Distances
        # ------------------------------------------------------------------ #
        wrist = landmarks[0]
        thumb = landmarks[4]
        index = landmarks[8]
        middle = landmarks[12]
        middle_mcp = landmarks[9]

        palm_size = max(0.05, math.hypot(middle_mcp.x - wrist.x, middle_mcp.y - wrist.y))
        scale = palm_size / self.NOMINAL_PALM_SIZE

        pinch_thresh = config.PINCH_THRESHOLD_NORM * scale
        dist_click = math.hypot(thumb.x - index.x, thumb.y - index.y)
        dist_right = math.hypot(thumb.x - middle.x, thumb.y - middle.y)

        # ------------------------------------------------------------------ #
        # 2. Velocity gate & Pinch Confidence Hysteresis
        # ------------------------------------------------------------------ #
        curr_time = time.monotonic()
        dt = curr_time - self.last_update
        self.last_update = curr_time

        velocity = 0.0
        if self.prev_wrist is not None and dt > 0.0:
            velocity = math.hypot(
                wrist.x - self.prev_wrist.x,
                wrist.y - self.prev_wrist.y,
            ) / max(dt, 1e-6)
        self.prev_wrist = wrist

        is_stable = velocity < (2.0 * scale)

        is_pinch_index = dist_click < pinch_thresh
        is_pinch_middle = dist_right < pinch_thresh

        if is_pinch_index and is_stable:
            if self.pinch_type != "LEFT":
                self.pinch_type = "LEFT"
                self.pinch_confidence = config.CONFIDENCE_GROWTH
            else:
                self.pinch_confidence += config.CONFIDENCE_GROWTH
        elif is_pinch_middle and is_stable:
            if self.pinch_type != "RIGHT":
                self.pinch_type = "RIGHT"
                self.pinch_confidence = config.CONFIDENCE_GROWTH
            else:
                self.pinch_confidence += config.CONFIDENCE_GROWTH
        else:
            self.pinch_confidence -= config.CONFIDENCE_DECAY
            if self.pinch_confidence <= 0.0:
                self.pinch_type = None
        self.pinch_confidence = max(0.0, min(1.0, self.pinch_confidence))

        # ------------------------------------------------------------------ #
        # 3. Rotation- & Scale-Invariant Finger Extension Engine
        # ------------------------------------------------------------------ #
        fingers_up = [False] * 5
        ext_mcp_thresh = 0.12 * scale

        for i, tip_idx in enumerate([8, 12, 16, 20]):
            pip_idx = tip_idx - 2
            mcp_idx = tip_idx - 3
            d_tip = math.hypot(landmarks[tip_idx].x - wrist.x, landmarks[tip_idx].y - wrist.y)
            d_pip = math.hypot(landmarks[pip_idx].x - wrist.x, landmarks[pip_idx].y - wrist.y)
            d_mcp = math.hypot(
                landmarks[tip_idx].x - landmarks[mcp_idx].x,
                landmarks[tip_idx].y - landmarks[mcp_idx].y,
            )
            extended_dist = (d_tip > d_pip * 1.08) and (d_mcp > ext_mcp_thresh)
            extended_y = (
                landmarks[tip_idx].y < landmarks[pip_idx].y
                and landmarks[pip_idx].y < landmarks[mcp_idx].y
            )
            fingers_up[i + 1] = extended_dist or extended_y

        thumb_tip = landmarks[4]
        thumb_ip = landmarks[3]
        index_mcp = landmarks[5]
        d_thumb_tip = math.hypot(thumb_tip.x - wrist.x, thumb_tip.y - wrist.y)
        d_thumb_ip = math.hypot(thumb_ip.x - wrist.x, thumb_ip.y - wrist.y)
        d_thumb_mcp = math.hypot(thumb_tip.x - index_mcp.x, thumb_tip.y - index_mcp.y)
        fingers_up[0] = (d_thumb_mcp > 0.055 * scale) and (d_thumb_tip > d_thumb_ip * 1.04)

        # ------------------------------------------------------------------ #
        # 4. Key Gestures & Mutually Exclusive Thumb States
        # ------------------------------------------------------------------ #
        d_idx_mcp = math.hypot(landmarks[8].x - landmarks[5].x, landmarks[8].y - landmarks[5].y)
        d_mid_mcp = math.hypot(landmarks[12].x - landmarks[9].x, landmarks[12].y - landmarks[9].y)
        d_rng_mcp = math.hypot(landmarks[16].x - landmarks[13].x, landmarks[16].y - landmarks[13].y)
        d_pnk_mcp = math.hypot(landmarks[20].x - landmarks[17].x, landmarks[20].y - landmarks[17].y)

        curled_thresh = 0.14 * scale
        curled_fingers = sum(1 for d in (d_idx_mcp, d_mid_mcp, d_rng_mcp, d_pnk_mcp) if d < curled_thresh)

        # Disjoint thumb states (resolved overlap)
        thumb_is_up = (
            thumb_tip.y < wrist.y - 0.05 * scale
            and thumb_tip.y < index_mcp.y - 0.01 * scale
            and d_thumb_mcp > 0.055 * scale
        )
        thumb_is_tucked = (not thumb_is_up) and (
            thumb_tip.y >= index_mcp.y - 0.01 * scale or d_thumb_mcp < 0.065 * scale
        )

        is_call_sign = (
            thumb_is_up
            and d_pnk_mcp > ext_mcp_thresh
            and d_idx_mcp < curled_thresh
            and d_mid_mcp < curled_thresh
            and d_rng_mcp < curled_thresh
        )

        is_thumbs_up = (
            thumb_is_up
            and curled_fingers >= 3
            and d_idx_mcp < curled_thresh
            and d_mid_mcp < curled_thresh
            and d_pnk_mcp < ext_mcp_thresh
            and not is_call_sign
        )

        is_fist = (curled_fingers >= 4) and thumb_is_tucked and (not is_thumbs_up)
        is_palm = all(fingers_up)
        is_peace = fingers_up[1] and fingers_up[2] and not fingers_up[3] and not fingers_up[4]
        is_rock = fingers_up[1] and not fingers_up[2] and not fingers_up[3] and fingers_up[4]

        # ------------------------------------------------------------------ #
        # 5. State Machine (Fist checked before Pinch; clicks gated by confidence)
        # ------------------------------------------------------------------ #
        pinch_ready = self.pinch_confidence >= config.GESTURE_CONFIDENCE_THRESHOLD
        if is_fist:
            self.state = "FIST"
            self.pinch_confidence = 0.0
            self.pinch_type = None
        elif is_pinch_index and self.pinch_type == "LEFT" and pinch_ready:
            self.state = "CLICK_LEFT"
        elif is_pinch_middle and self.pinch_type == "RIGHT" and pinch_ready:
            self.state = "CLICK_RIGHT"
        elif is_peace:
            self.state = "SCROLL"
        elif is_palm:
            self.state = "MOVE"
        else:
            self.state = "IDLE"

        # ------------------------------------------------------------------ #
        # 6. Advanced Gesture Flags (Overlay Canvas & Sleep)
        # ------------------------------------------------------------------ #
        is_eraser_gesture = fingers_up[1] and fingers_up[2] and fingers_up[3] and not fingers_up[4]

        raw_draw = (
            fingers_up[1]
            and not fingers_up[2]
            and not fingers_up[3]
            and not is_rock
            and not is_pinch_index
            and not is_eraser_gesture
            and not is_call_sign
            and not is_thumbs_up
        )

        if raw_draw:
            self.draw_hysteresis = 2
            is_draw_gesture = True
        elif (
            self.draw_hysteresis > 0
            and not is_rock
            and not is_peace
            and not is_fist
            and not is_eraser_gesture
            and not is_call_sign
        ):
            self.draw_hysteresis -= 1
            is_draw_gesture = True
        else:
            self.draw_hysteresis = 0
            is_draw_gesture = False

        if self.state in ("CLICK_LEFT", "CLICK_RIGHT") or is_pinch_index or is_pinch_middle:
            reported_conf = round(self.pinch_confidence, 3)
        elif self.state != "IDLE":
            reported_conf = 1.0
        else:
            reported_conf = round(self.pinch_confidence, 3)

        return self.state, {
            "confidence": reported_conf,
            "pinch_dist": dist_click,
            "fingers_up": fingers_up,
            "is_toggle": is_rock,
            "is_draw": is_draw_gesture,
            "is_hover": is_peace,
            "is_eraser": is_eraser_gesture,
            "is_fist": is_fist,
            "is_call_sign": is_call_sign,
            "is_thumbs_up": is_thumbs_up,
        }
