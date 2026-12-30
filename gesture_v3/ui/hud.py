# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# ==============================================================================
# PROJECT J.A.R.V.I.S — AI HAND GESTURE WORKSTATION
# AUTHOR / CREATOR: Soumya Shrichandani
# COPYRIGHT (C) 2026 SOUMYA SHRICHANDANI. ALL RIGHTS RESERVED.
# ==============================================================================

from __future__ import annotations

from collections import deque
import cv2
import numpy as np
from gesture_v3 import config


class CinematicHUD:
    """
    UI Layer.
    Renders holographic hand reticle overlay with anti-flicker trail buffering.
    """

    def __init__(self):
        self.trail = deque(maxlen=20)
        self.pulse_phase = 0.0
        self.skeleton_phase = 0.0
        self.lost_frames = 0

    def draw(self, img, hand_landmarks, state, confidence):
        """
        Draw the HUD reticle and trail.
        :param img: Canvas (BGR image)
        :param hand_landmarks: MediaPipe landmarks
        :param state: Current Intent State
        :param confidence: Gesture Confidence (0-1)
        """
        if not hand_landmarks:
            self.lost_frames += 1
            if self.lost_frames > 8:
                self.trail.clear()
            return

        self.lost_frames = 0
        h, w, _ = img.shape

        idx_base = hand_landmarks[5]
        pinky_base = hand_landmarks[17]
        wrist = hand_landmarks[0]

        cx = int((idx_base.x + pinky_base.x + wrist.x) / 3 * w)
        cy = int((idx_base.y + pinky_base.y + wrist.y) / 3 * h)

        self.trail.appendleft((cx, cy))

        # 1. Draw Trail
        for i in range(1, len(self.trail)):
            thickness = int(np.sqrt(20 / i) * 2)
            cv2.line(img, self.trail[i - 1], self.trail[i], config.COLOR_IDLE, thickness)

        # 2. Draw Reticle (single phase increment per draw call)
        self.pulse_phase += 0.1
        radius = int(40 + np.sin(self.pulse_phase) * 5)

        color = config.COLOR_IDLE
        if state == "MOVE":
            color = config.COLOR_MOVE
            radius = 20
        elif state == "CLICK_LEFT":
            color = config.COLOR_CLICK
            radius = 35
            cv2.circle(img, (cx, cy), radius, color, 3)
        elif state == "CLICK_RIGHT":
            color = config.COLOR_RIGHT_CLICK
            radius = 35
            cv2.putText(img, "R", (cx - 10, cy + 10), cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2)
        elif state == "DRAG_ACTIVE":
            color = config.COLOR_DRAG_ACTIVE
            radius = 35
            cv2.circle(img, (cx, cy), radius, color, 4)
            cv2.rectangle(img, (cx - 10, cy - 10), (cx + 10, cy + 10), color, -1)
        elif state == "FIST":
            color = (0, 165, 255)
            radius = 30
            cv2.putText(img, "TOGGLE", (cx - 25, cy - 40), cv2.FONT_HERSHEY_PLAIN, 1, color, 1)
        elif state == "SCROLL":
            color = config.COLOR_SCROLL
            radius = 45
            cv2.arrowedLine(img, (cx, cy - 20), (cx, cy - 60), color, 2)
            cv2.arrowedLine(img, (cx, cy + 20), (cx, cy + 60), color, 2)

        cv2.ellipse(img, (cx, cy), (radius, radius), self.pulse_phase * 50, 0, 270, color, 2)

        # 3. Text Label
        cv2.putText(
            img,
            f"STATUS: {state} ({int(round(max(0.0, min(1.0, confidence)) * 100))}%)",
            (cx + 50, cy - 50),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (200, 200, 200),
            1,
        )

    def draw_cyber_skeleton(self, img, hand_landmarks, state="IDLE", draw_mode=False, sleep_mode=False):
        """
        Futuristic Holographic Cyber Skeleton Overlay (camera preview only).
        """
        if not hand_landmarks:
            return

        try:
            h, w, _ = img.shape
            pts = [(int(lm.x * w), int(lm.y * h)) for lm in hand_landmarks]

            if sleep_mode:
                bone_color = (0, 160, 220)
                core_color = (0, 120, 200)
                accent_color = (0, 180, 255)
            elif draw_mode:
                bone_color = (255, 230, 0)
                core_color = (255, 200, 0)
                accent_color = (0, 255, 255)
            else:
                bone_color = (255, 210, 30)
                core_color = (255, 180, 0)
                accent_color = (0, 255, 200)

            connections = [
                (0, 1), (0, 5), (0, 17), (0, 9), (5, 9), (9, 13), (13, 17),
                (1, 2), (2, 3), (3, 4),
                (5, 6), (6, 7), (7, 8),
                (9, 10), (10, 11), (11, 12),
                (13, 14), (14, 15), (15, 16),
                (17, 18), (18, 19), (19, 20),
            ]

            for p1_idx, p2_idx in connections:
                cv2.line(img, pts[p1_idx], pts[p2_idx], bone_color, 1, cv2.LINE_AA)

            for idx, pt in enumerate(pts):
                if idx in (4, 8, 12, 16, 20):
                    cv2.circle(img, pt, 5, accent_color, 1, cv2.LINE_AA)
                    cv2.circle(img, pt, 2, (255, 255, 255), -1, cv2.LINE_AA)
                else:
                    cv2.circle(img, pt, 3, bone_color, 1, cv2.LINE_AA)
                    cv2.circle(img, pt, 1, (255, 255, 255), -1, cv2.LINE_AA)

            cv2.circle(img, pts[8], 8, accent_color, 1, cv2.LINE_AA)

            core_cx = (pts[0][0] + pts[5][0] + pts[17][0]) // 3
            core_cy = (pts[0][1] + pts[5][1] + pts[17][1]) // 3

            # Dedicated skeleton animation phase (avoids double-incrementing pulse_phase)
            self.skeleton_phase += 0.05
            core_r = int(14 + np.sin(self.skeleton_phase * 2) * 2)

            cv2.circle(img, (core_cx, core_cy), 4, (255, 255, 255), -1, cv2.LINE_AA)
            cv2.circle(img, (core_cx, core_cy), 7, core_color, 1, cv2.LINE_AA)

            rot_deg = int((self.skeleton_phase * 90) % 360)
            cv2.ellipse(img, (core_cx, core_cy), (core_r, core_r), rot_deg, 0, 70, accent_color, 1, cv2.LINE_AA)
            cv2.ellipse(img, (core_cx, core_cy), (core_r, core_r), rot_deg + 120, 0, 70, accent_color, 1, cv2.LINE_AA)
            cv2.ellipse(img, (core_cx, core_cy), (core_r, core_r), rot_deg + 240, 0, 70, accent_color, 1, cv2.LINE_AA)
        except Exception as exc:
            print(f"[CinematicHUD] Skeleton draw error: {exc}")
