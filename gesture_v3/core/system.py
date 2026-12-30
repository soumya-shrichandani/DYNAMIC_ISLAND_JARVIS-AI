# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# ==============================================================================
# PROJECT J.A.R.V.I.S — AI HAND GESTURE WORKSTATION
# AUTHOR / CREATOR: Soumya Shrichandani
# COPYRIGHT (C) 2026 SOUMYA SHRICHANDANI. ALL RIGHTS RESERVED.
# ==============================================================================

"""
Project J.A.R.V.I.S — Core Application Loop (V3.5 Safe & Resource-Clean Edition)
Orchestrates: Camera -> Tracker -> Smoother -> Intent -> Physics -> UI -> Display
"""

from __future__ import annotations

import time
import cv2
import numpy as np
import pyautogui

from gesture_v3 import config
from gesture_v3.perception.tracker import HandTracker


class SystemController:
    """Main application loop and master state machine."""

    def __init__(self):
        self.running = True
        self.cap = None
        self.tracker = None

        # Open camera with clean release before fallback
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            cap.release()
            cap = cv2.VideoCapture(1)
        self.cap = cap

        if not self.cap.isOpened():
            self.cap.release()
            self.cap = None
            raise RuntimeError("No webcam could be opened (tried indices 0 and 1).")

        # Optimize camera pipeline: MJPG + 1-frame buffer for low latency
        self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        self.cap.set(cv2.CAP_PROP_FPS, config.TARGET_FPS)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        try:
            self.tracker = HandTracker()
        except Exception:
            if self.cap is not None:
                self.cap.release()
                self.cap = None
            raise

        self.start_time = time.monotonic()
        self.fps = float(config.TARGET_FPS)

        # Sleep mode state (Thumbs-Up gesture)
        self.sleep_mode = False
        self.sleep_toggle_start = None
        self.sleep_toggle_latched = False
        self.sleep_lost_frames = 0
        self.last_sleep_toggle_time = 0.0

        # Overlay Canvas mode state (Rock sign)
        self.draw_mode = False
        self.draw_toggle_start = None
        self.draw_toggle_latched = False
        self.last_draw_toggle_time = 0.0

        # Fist-clear state (canvas mode)
        self.fist_clear_start = None
        self.fist_clear_latched = False
        self.fist_frame_count = 0
        self.FIST_CONFIRM_FRAMES = 8

        # Radial wheel state
        self.radial_trigger_start = None
        self.radial_trigger_latched = False

        # Normal mouse mode state
        self.drag_active = False
        self.drag_toggle_latched = False
        self.last_toggle_time = 0.0
        self.last_click_time = 0.0
        self.prev_hand_x = None
        self.prev_hand_y = None
        self.last_scroll_y = None

    def _release_drag(self) -> None:
        if self.drag_active:
            try:
                pyautogui.mouseUp()
            except pyautogui.FailSafeException:
                pass
            except Exception as exc:
                print(f"[GestureSystem] mouseUp warning: {exc}")
            self.drag_active = False

    def _drain_ipc_commands(self, ipc, overlay, smoother, pen_smoother, cursor) -> None:
        if ipc is None:
            return
        while True:
            try:
                req = ipc.commands.get_nowait()
            except Exception:
                break
            cmd = str(req.get("cmd") or "").strip().lower()
            if cmd == "set_mode":
                mode = str(req.get("mode") or "").strip().lower()
                if mode in ("drawing", "canvas", "draw"):
                    self.sleep_mode = False
                    self.draw_mode = True
                    self._release_drag()
                    self._reset_tracking_state(smoother, pen_smoother, overlay)
                    cursor.reset()
                    overlay.show()
                    overlay.show_pill("CANVAS OVERLAY: ON", color="#00FFFF", duration=1.8)
                elif mode == "mouse":
                    self.sleep_mode = False
                    self.draw_mode = False
                    self._release_drag()
                    self._reset_tracking_state(smoother, pen_smoother, overlay)
                    cursor.reset()
                    overlay.hide()
                elif mode == "sleep":
                    self.sleep_mode = True
                    self._release_drag()
                    self._reset_tracking_state(smoother, pen_smoother, overlay)
                    cursor.reset()
                    overlay.hide()
                ipc.update_state(draw_mode=self.draw_mode, sleep_mode=self.sleep_mode)
            elif cmd == "set_color":
                hex_col = str(req.get("color") or config.COLOR_DRAW_LINE).strip()
                label = req.get("label")
                if hex_col.startswith("#") and len(hex_col) == 7:
                    overlay.set_active_color(hex_col.upper(), label)
            elif cmd == "clear_canvas":
                if self.draw_mode or overlay.is_visible:
                    overlay.show()
                    overlay.clear_canvas()
            elif cmd == "save_canvas":
                overlay.save_artwork()
            elif cmd == "draw_strokes":
                strokes = req.get("strokes") or []
                animate = bool(req.get("animate", True))
                label = str(req.get("label") or "")
                self.sleep_mode = False
                self.draw_mode = True
                self._release_drag()
                self._reset_tracking_state(smoother, pen_smoother, overlay)
                cursor.reset()
                overlay.show()
                ipc.update_state(draw_mode=self.draw_mode, sleep_mode=self.sleep_mode)
                if strokes:
                    overlay.draw_normalized_strokes(strokes, animate=animate, label=label)
            elif cmd == "quit":
                self.running = False
                break

    def _reset_tracking_state(self, smoother, pen_smoother, overlay) -> None:
        self.prev_hand_x = None
        self.prev_hand_y = None
        self.last_scroll_y = None
        self.drag_toggle_latched = False
        smoother.reset()
        pen_smoother.reset()
        if overlay is not None:
            overlay.lift_pen()
            overlay.hide_reticles()
            overlay.close_radial_wheel()

    def run(self) -> None:
        print(f"[{config.APP_NAME}] Workstation Initialized | Developed by Soumya Shrichandani.")
        print("  • Thumbs-Up (Hold 0.45s): Sleep / Wake")
        print("  • Rock Sign (Hold 0.8s): Toggle Desktop Overlay Canvas")
        print("  • Press 'Q' to Quit.\n")

        from gesture_v3.control.mouse_physics import PhysicsCursor
        from gesture_v3.drawing.desktop_overlay import DesktopOverlay
        from gesture_v3.intent.classifier import GestureClassifier
        from gesture_v3.perception.adaptive_smoother import AdaptiveSmoother
        from gesture_v3.perception.smoothing import OneEuroFilter
        from gesture_v3.ui.hud import CinematicHUD

        overlay = None
        ipc = None
        consecutive_read_failures = 0
        max_read_failures = 30

        try:
            if self.cap is None or not self.cap.isOpened():
                print("[GestureSystem] Camera is not open; exiting cleanly.")
                return

            from gesture_v3.ipc import GestureIPCServer
            ipc = GestureIPCServer()
            ipc.update_state(draw_mode=self.draw_mode, sleep_mode=self.sleep_mode)
            ipc.start()

            now_init = time.monotonic()
            smoother = OneEuroFilter(
                now_init,
                [0.5, 0.5],
                min_cutoff=config.ONE_EURO_MIN_CUTOFF,
                beta=config.ONE_EURO_BETA,
                d_cutoff=config.ONE_EURO_D_CUTOFF,
            )
            classifier = GestureClassifier()
            cursor = PhysicsCursor()
            hud = CinematicHUD()
            overlay = DesktopOverlay()
            pen_smoother = AdaptiveSmoother()

            last_time = now_init

            while self.running:
                if self.cap is None or not self.cap.isOpened():
                    print("[GestureSystem] Camera disconnected; exiting loop.")
                    break

                current_time = time.monotonic()
                dt = current_time - last_time
                last_time = current_time
                if dt > 0.0:
                    self.fps = 0.90 * self.fps + 0.10 * (1.0 / dt)
                fps = self.fps

                self._drain_ipc_commands(ipc, overlay, smoother, pen_smoother, cursor)
                if not self.running:
                    break

                success, img = self.cap.read()
                if not success or img is None:
                    consecutive_read_failures += 1
                    if consecutive_read_failures >= max_read_failures:
                        print(f"[GestureSystem] {consecutive_read_failures} consecutive camera read failures; exiting.")
                        break
                    time.sleep(0.03)
                    continue
                consecutive_read_failures = 0

                img = cv2.flip(img, 1)
                img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                h_img, w_img = img.shape[:2]

                frame_ts_ms = (current_time - self.start_time) * 1000.0
                detection_result = self.tracker.process(img_rgb, frame_ts_ms)

                delta_x = delta_y = 0.0
                state = "IDLE"
                confidence = 0.0
                canvas_toggle_progress = 0.0
                sleep_toggle_progress = 0.0
                loop_now = time.monotonic()

                if detection_result.hand_landmarks:
                    hand_landmarks = detection_result.hand_landmarks[0]

                    raw_point = hand_landmarks[5]
                    norm_x, norm_y = raw_point.x, raw_point.y
                    filtered_pos = smoother(current_time, [norm_x, norm_y])
                    curr_x, curr_y = filtered_pos[0], filtered_pos[1]

                    if self.prev_hand_x is not None and self.prev_hand_y is not None:
                        delta_x = curr_x - self.prev_hand_x
                        delta_y = curr_y - self.prev_hand_y
                    self.prev_hand_x = curr_x
                    self.prev_hand_y = curr_y

                    state, meta = classifier.process(hand_landmarks)
                    raw_state = state
                    confidence = meta.get("confidence", 0.0)
                    is_toggle_gesture = meta.get("is_toggle", False)
                    is_call_sign = meta.get("is_call_sign", False)
                    is_thumbs_up = meta.get("is_thumbs_up", False)
                    is_fist = meta.get("is_fist", False)

                    screen_w, screen_h = config.get_screen_size()
                    raw_tip = hand_landmarks[8]
                    mx, my = config.CANVAS_MARGIN_X, config.CANVAS_MARGIN_Y
                    clamped_x = max(mx, min(1.0 - mx, float(raw_tip.x)))
                    clamped_y = max(my, min(1.0 - my, float(raw_tip.y)))
                    raw_screen_x = (clamped_x - mx) / (1.0 - 2 * mx) * screen_w
                    raw_screen_y = (clamped_y - my) / (1.0 - 2 * my) * screen_h

                    screen_x, screen_y = pen_smoother.update(raw_screen_x, raw_screen_y, dt=dt)

                    hud.draw_cyber_skeleton(
                        img,
                        hand_landmarks,
                        state=state,
                        draw_mode=self.draw_mode,
                        sleep_mode=self.sleep_mode,
                    )

                    # 1. Sleep / Wake Gesture (Thumbs-Up)
                    if is_thumbs_up:
                        self.sleep_lost_frames = 0
                        if self.sleep_toggle_start is None:
                            self.sleep_toggle_start = loop_now
                        elapsed_sleep = loop_now - self.sleep_toggle_start
                        sleep_toggle_progress = min(1.0, elapsed_sleep / config.SLEEP_TOGGLE_HOLD_TIME)

                        if (
                            elapsed_sleep >= config.SLEEP_TOGGLE_HOLD_TIME
                            and not self.sleep_toggle_latched
                            and (loop_now - self.last_sleep_toggle_time) > config.SLEEP_TOGGLE_COOLDOWN
                        ):
                            self.sleep_mode = not self.sleep_mode
                            self.last_sleep_toggle_time = loop_now
                            self.sleep_toggle_latched = True
                            self.sleep_toggle_start = None
                            sleep_toggle_progress = 0.0
                            self._release_drag()
                            self._reset_tracking_state(smoother, pen_smoother, overlay)
                            if ipc is not None:
                                ipc.update_state(draw_mode=self.draw_mode, sleep_mode=self.sleep_mode)
                            if self.sleep_mode:
                                overlay.show_pill("SYSTEM SLEEP: ACTIVE", color="#FFD700", duration=2.5)
                            else:
                                overlay.show_pill("SYSTEM AWAKE: ACTIVE", color="#00FFFF", duration=2.0)
                    else:
                        self.sleep_lost_frames += 1
                        if self.sleep_lost_frames > 4:
                            self.sleep_toggle_start = None
                            self.sleep_toggle_latched = False
                            sleep_toggle_progress = 0.0

                    # 2. Sleep Mode Active
                    if self.sleep_mode:
                        overlay.lift_pen()
                        overlay.hide_reticles()
                        cx_img, cy_img = w_img // 2, h_img // 2
                        cv2.circle(img, (cx_img, cy_img), 45, (0, 180, 255), 2, cv2.LINE_AA)
                        cv2.putText(img, "Z z Z", (cx_img - 22, cy_img + 8), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 220, 255), 2, cv2.LINE_AA)
                        cv2.putText(img, "WORKSTATION IN SLEEP MODE", (cx_img - 150, cy_img + 75), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 220, 255), 2, cv2.LINE_AA)
                        cv2.putText(img, "SHOW THUMBS-UP (0.45s) TO WAKE UP", (cx_img - 165, cy_img + 105), cv2.FONT_HERSHEY_PLAIN, 1.1, (200, 200, 200), 1, cv2.LINE_AA)
                        if sleep_toggle_progress > 0.0:
                            cv2.ellipse(img, (cx_img, cy_img), (65, 65), -90, 0, int(sleep_toggle_progress * 360), (0, 255, 0), 4, cv2.LINE_AA)
                            cv2.putText(img, f"WAKING UP: {int(sleep_toggle_progress * 100)}%", (cx_img - 90, cy_img - 80), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2, cv2.LINE_AA)

                    # 3. Workstation Awake
                    else:
                        if sleep_toggle_progress > 0.0:
                            cx_img, cy_img = w_img // 2, h_img // 2
                            cv2.ellipse(img, (cx_img, cy_img), (55, 55), -90, 0, int(sleep_toggle_progress * 360), (0, 220, 255), 4, cv2.LINE_AA)
                            cv2.putText(img, f"ENTERING SLEEP: {int(sleep_toggle_progress * 100)}%", (cx_img - 110, cy_img + 85), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 220, 255), 2, cv2.LINE_AA)

                        # Rock Sign Mode Toggle (Desktop Overlay Canvas on/off)
                        if is_toggle_gesture and not overlay.radial_active:
                            if self.draw_toggle_start is None:
                                self.draw_toggle_start = loop_now
                            elapsed_draw = loop_now - self.draw_toggle_start
                            canvas_toggle_progress = min(1.0, elapsed_draw / config.DRAW_TOGGLE_HOLD_TIME)
                            overlay.update_pill_hold(canvas_toggle_progress)

                            if (
                                elapsed_draw >= config.DRAW_TOGGLE_HOLD_TIME
                                and not self.draw_toggle_latched
                                and (loop_now - self.last_draw_toggle_time) > config.DRAW_TOGGLE_COOLDOWN
                            ):
                                self.draw_mode = not self.draw_mode
                                self.last_draw_toggle_time = loop_now
                                self.draw_toggle_latched = True
                                self.draw_toggle_start = None
                                canvas_toggle_progress = 0.0
                                self._release_drag()
                                self._reset_tracking_state(smoother, pen_smoother, overlay)
                                cursor.reset()

                                if self.draw_mode:
                                    overlay.show()
                                    overlay.show_pill("CANVAS OVERLAY: ON", color="#00FFFF", duration=1.5)
                                else:
                                    overlay.hide()
                                if ipc is not None:
                                    ipc.update_state(draw_mode=self.draw_mode, sleep_mode=self.sleep_mode)
                        else:
                            self.draw_toggle_start = None
                            self.draw_toggle_latched = False

                        # Canvas Overlay Mode
                        if self.draw_mode:
                            tool_state = "IDLE"
                            if overlay.radial_active:
                                tool_state = "COLOR WHEEL"
                                overlay.lift_pen()
                                overlay.hide_reticles()
                                if overlay.update_radial_wheel(screen_x, screen_y):
                                    self.radial_trigger_latched = False
                                    self.radial_trigger_start = None
                                if is_fist or is_toggle_gesture:
                                    overlay.close_radial_wheel()
                            elif is_call_sign:
                                overlay.lift_pen()
                                overlay.hide_reticles()
                                if self.radial_trigger_start is None:
                                    self.radial_trigger_start = loop_now
                                if (loop_now - self.radial_trigger_start) >= config.RADIAL_TRIGGER_HOLD_TIME and not self.radial_trigger_latched:
                                    overlay.open_radial_wheel()
                                    self.radial_trigger_latched = True
                                    tool_state = "COLOR WHEEL"
                            else:
                                self.radial_trigger_start = None
                                self.radial_trigger_latched = False

                                if meta.get("is_eraser", False):
                                    overlay.erase_at(screen_x, screen_y, radius=config.ERASER_RADIUS)
                                    tool_state = "ERASER (3-FINGER)"
                                elif meta.get("is_hover", False):
                                    overlay.hover_reticle(screen_x, screen_y)
                                    tool_state = "HOVER (2-FINGER)"
                                elif meta.get("is_draw", False):
                                    overlay.draw_stroke(screen_x, screen_y)
                                    tool_state = "DRAWING (1-FINGER)"
                                elif is_fist:
                                    overlay.lift_pen()
                                    overlay.hide_reticles()
                                    tool_state = "CLEAR_PENDING"
                                    self.fist_frame_count += 1
                                    if self.fist_frame_count >= self.FIST_CONFIRM_FRAMES:
                                        if self.fist_clear_start is None:
                                            self.fist_clear_start = loop_now
                                        held_fist = loop_now - self.fist_clear_start
                                        prog = min(1.0, held_fist / config.FIST_CLEAR_HOLD_TIME)
                                        bar_full = int(w_img * 0.4)
                                        bar_x = (w_img - bar_full) // 2
                                        bar_y = max(20, h_img - 80)
                                        cv2.rectangle(img, (bar_x, bar_y), (bar_x + bar_full, bar_y + 14), (40, 40, 40), -1)
                                        cv2.rectangle(img, (bar_x, bar_y), (bar_x + int(bar_full * prog), bar_y + 14), (0, 80, 255), -1)
                                        cv2.putText(img, f"HOLD TO CLEAR: {int(prog * 100)}%", (bar_x, bar_y - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 80, 255), 1)
                                        if held_fist >= config.FIST_CLEAR_HOLD_TIME and not self.fist_clear_latched:
                                            overlay.clear_canvas()
                                            self.fist_clear_latched = True
                                            tool_state = "CANVAS_CLEARED"
                                else:
                                    overlay.lift_pen()
                                    overlay.hide_reticles()

                            if not is_fist:
                                self.fist_frame_count = 0
                                self.fist_clear_start = None
                                self.fist_clear_latched = False

                            cv2.putText(img, "CANVAS OVERLAY: ACTIVE", (20, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 0), 2, cv2.LINE_AA)
                            cv2.putText(img, f"TOOL: {tool_state}  |  KEYS [1-5]: Colors", (20, 98), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (200, 255, 255), 1, cv2.LINE_AA)
                            cv2.putText(img, "1-FINGER:Draw  2-FINGER:Hover  3-FINGER:Erase  THUMB+PINKY:Wheel  FIST:Clear", (20, 125), cv2.FONT_HERSHEY_PLAIN, 0.95, (180, 180, 180), 1, cv2.LINE_AA)

                        # Normal Mouse Mode
                        else:
                            try:
                                if state == "FIST" and not is_thumbs_up and sleep_toggle_progress == 0.0:
                                    if not self.drag_toggle_latched and (loop_now - self.last_toggle_time > config.DRAG_TOGGLE_COOLDOWN):
                                        self.drag_active = not self.drag_active
                                        self.drag_toggle_latched = True
                                        self.last_toggle_time = loop_now
                                        if self.drag_active:
                                            pyautogui.mouseDown()
                                        else:
                                            pyautogui.mouseUp()
                                else:
                                    self.drag_toggle_latched = False

                                if self.drag_active:
                                    state = "DRAG_ACTIVE"
                                    if raw_state in ("MOVE", "IDLE", "FIST"):
                                        cursor.update_relative(delta_x, delta_y, dt)
                                else:
                                    if state == "MOVE":
                                        cursor.update_relative(delta_x, delta_y, dt)
                                    elif state == "CLICK_LEFT":
                                        if (loop_now - self.last_click_time) > config.CLICK_COOLDOWN:
                                            pyautogui.click()
                                            self.last_click_time = loop_now
                                            cv2.circle(img, (int(norm_x * w_img), int(norm_y * h_img)), 50, config.COLOR_CLICK, 4)
                                    elif state == "CLICK_RIGHT":
                                        if (loop_now - self.last_click_time) > config.CLICK_COOLDOWN:
                                            pyautogui.rightClick()
                                            self.last_click_time = loop_now
                                    elif state == "SCROLL":
                                        if self.last_scroll_y is not None:
                                            dy = norm_y - self.last_scroll_y
                                            if abs(dy) > 0.005:
                                                pyautogui.scroll(int(-dy * config.SCROLL_SPEED * 100))
                                        self.last_scroll_y = norm_y
                                    else:
                                        self.last_scroll_y = None
                            except pyautogui.FailSafeException:
                                print("[GestureSystem] PyAutoGUI FailSafe triggered — releasing drag and stopping.")
                                self._release_drag()
                                self.running = False
                                break

                            hud.draw(img, hand_landmarks, state, confidence)

                            if canvas_toggle_progress > 0.0:
                                cx_img, cy_img = w_img // 2, h_img // 2
                                cv2.ellipse(img, (cx_img, cy_img), (50, 50), -90, 0, int(canvas_toggle_progress * 360), (0, 255, 255), 4, cv2.LINE_AA)
                                cv2.putText(img, f"ENTERING CANVAS: {int(canvas_toggle_progress * 100)}%", (cx_img - 130, cy_img + 85), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2, cv2.LINE_AA)

                else:
                    # Hand lost cleanup
                    self._release_drag()
                    self._reset_tracking_state(smoother, pen_smoother, overlay)
                    cursor.reset()

                    self.draw_toggle_start = None
                    self.draw_toggle_latched = False
                    self.sleep_lost_frames += 1
                    if self.sleep_lost_frames > 4:
                        self.sleep_toggle_start = None
                        self.sleep_toggle_latched = False
                    self.fist_clear_start = None
                    self.fist_clear_latched = False
                    self.fist_frame_count = 0
                    self.radial_trigger_start = None
                    self.radial_trigger_latched = False

                    if not self.draw_mode and not self.sleep_mode:
                        classifier.process(None)
                        hud.draw(img, None, "IDLE", 0.0)

                # System Info & HUD Telemetry
                fps_val = int(round(fps))
                fps_color = (0, 255, 0) if fps_val >= 25 else ((0, 255, 255) if fps_val >= 18 else (0, 165, 255))
                status_tag = "SLEEPING" if self.sleep_mode else ("CANVAS OVERLAY" if self.draw_mode else "MOUSE")
                cv2.putText(img, f"J.A.R.V.I.S  |  FPS: {fps_val}  |  [{status_tag}]", (20, 30), cv2.FONT_HERSHEY_PLAIN, 1.2, fps_color, 1, cv2.LINE_AA)

                band_h = min(56, h_img)
                if band_h > 0:
                    band_y = h_img - band_h
                    band_roi = img[band_y:h_img, 0:w_img]
                    dark_tint = np.full_like(band_roi, (8, 10, 16))
                    cv2.addWeighted(dark_tint, 0.70, band_roi, 0.30, 0, band_roi)
                    accent_col = (0, 180, 255) if self.sleep_mode else (0, 180, 180)
                    cv2.line(img, (0, band_y), (w_img, band_y), accent_col, 1)
                    if band_h >= 40:
                        mode_badge = "[ STANDBY / SLEEP ]" if self.sleep_mode else "[ SYSTEM ACTIVE ]"
                        cv2.putText(img, mode_badge, (20, band_y + 16), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (0, 255, 255) if not self.sleep_mode else (0, 200, 255), 1, cv2.LINE_AA)
                        cv2.putText(img, "MADE BY - Soumya Shrichandani", (20, band_y + 34), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (220, 220, 220), 1, cv2.LINE_AA)
                        label_v3 = "AI WORKSTATION v3.5"
                        (tw, _), _ = cv2.getTextSize(label_v3, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)
                        cv2.putText(img, label_v3, (w_img - tw - 20, band_y + min(50, band_h - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (0, 200, 180), 1, cv2.LINE_AA)

                cv2.imshow(config.APP_NAME, img)
                overlay.update()

                try:
                    if cv2.getWindowProperty(config.APP_NAME, cv2.WND_PROP_VISIBLE) < 1:
                        self.running = False
                        break
                except Exception:
                    self.running = False
                    break

                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), ord("Q")):
                    self.running = False
                elif key == 27:
                    if self.draw_mode and overlay.radial_active:
                        overlay.close_radial_wheel()
                    else:
                        self.running = False
                elif key in config.KEYBOARD_COLOR_MAP and self.draw_mode:
                    hex_col, name = config.KEYBOARD_COLOR_MAP[key]
                    overlay.set_active_color(hex_col, name)
                elif self.draw_mode:
                    if key in (ord("c"), ord("C")):
                        overlay.clear_canvas()
                    elif key in (ord("s"), ord("S")):
                        overlay.save_artwork()
        finally:
            if ipc is not None:
                try:
                    ipc.stop()
                except Exception as exc:
                    print(f"[GestureSystem] IPC stop warning: {exc}")
            self._release_drag()
            if overlay is not None:
                overlay.destroy()
            if self.cap is not None:
                try:
                    self.cap.release()
                except Exception as exc:
                    print(f"[GestureSystem] Camera release warning: {exc}")
                self.cap = None
            if self.tracker is not None:
                try:
                    self.tracker.close()
                except Exception as exc:
                    print(f"[GestureSystem] Tracker close warning: {exc}")
                self.tracker = None
            cv2.destroyAllWindows()
