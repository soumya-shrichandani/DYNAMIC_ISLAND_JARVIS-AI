"""
JARVIS - Focus Shield & Live Countdown Engine
Manages distraction-guarded deep-work sessions (Study, Coding, Focus) with live countdown
updates for the Dynamic Island pill, gentle distraction nudges/minimizing, and quiet alerts.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import ctypes
import platform
import re
import threading
import time
from typing import Callable, Dict, List, Optional, Tuple

_DEFAULT_DISTRACTOR_RE = re.compile(
    r"\b(?:instagram|reels|facebook|tiktok|netflix|hotstar|prime\s+video|twitch|"
    r"valorant|steam|epic\s+games|gta\s*[v45]?|red\s+dead|spotify\s+free|shorts)\b",
    re.IGNORECASE,
)


def _active_window_title_and_hwnd() -> Tuple[str, int]:
    if platform.system() != "Windows":
        return "", 0
    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        hwnd = int(user32.GetForegroundWindow() or 0)
        if not hwnd:
            return "", 0
        length = int(user32.GetWindowTextLengthW(hwnd))
        if length <= 0:
            return "", hwnd
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        return str(buf.value or ""), hwnd
    except Exception:
        return "", 0


def _minimize_hwnd(hwnd: int) -> bool:
    if platform.system() != "Windows" or not hwnd:
        return False
    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        return bool(user32.ShowWindow(ctypes.c_void_p(hwnd), 6))  # SW_MINIMIZE = 6
    except Exception:
        return False


class FocusShieldEngine:
    """Thread-safe Pomodoro/Focus Shield timer with Dynamic Island ticker and distraction guard."""

    def __init__(self):
        self._lock = threading.Lock()
        self._active = False
        self._label = "Focus"
        self._total_seconds = 0
        self._end_mono = 0.0
        self._auto_minimize = True
        self._suppressed_alerts = 0
        self._last_nudge_mono = 0.0
        self._stop_ev = threading.Event()
        self._thread: Optional[threading.Thread] = None
        # (active, label, remaining_s, total_s)
        self._tick_callbacks: List[Callable[[bool, str, int, int], None]] = []
        # (event_type, label, message) -> "started" | "finished" | "stopped" | "nudge"
        self._event_callbacks: List[Callable[[str, str, str], None]] = []

    @property
    def active(self) -> bool:
        with self._lock:
            return self._active

    def add_tick_callback(self, cb: Callable[[bool, str, int, int], None]) -> None:
        with self._lock:
            self._tick_callbacks.append(cb)

    def add_event_callback(self, cb: Callable[[str, str, str], None]) -> None:
        with self._lock:
            self._event_callbacks.append(cb)

    def note_suppressed_alert(self) -> None:
        with self._lock:
            if self._active:
                self._suppressed_alerts += 1

    def status(self) -> Dict[str, object]:
        with self._lock:
            rem = max(0, int(round(self._end_mono - time.monotonic()))) if self._active else 0
            return {
                "active": self._active,
                "label": self._label,
                "remaining_seconds": rem,
                "total_seconds": self._total_seconds,
                "suppressed_alerts": self._suppressed_alerts,
            }

    def _emit_tick(self, active: bool, label: str, remaining_s: int, total_s: int) -> None:
        with self._lock:
            cbs = list(self._tick_callbacks)
        for cb in cbs:
            try:
                cb(active, label, remaining_s, total_s)
            except Exception as exc:
                print(f"[FocusShield] Tick callback error: {exc}")

    def _emit_event(self, kind: str, label: str, msg: str) -> None:
        with self._lock:
            cbs = list(self._event_callbacks)
        for cb in cbs:
            try:
                cb(kind, label, msg)
            except Exception as exc:
                print(f"[FocusShield] Event callback error: {exc}")

    def start(self, minutes: int = 25, label: str = "Focus", auto_minimize: bool = True) -> Dict[str, object]:
        mins = max(1, min(240, int(minutes or 25)))
        clean_lbl = (str(label or "Focus").strip() or "Focus")[:22]
        total_s = mins * 60

        with self._lock:
            old_ev = self._stop_ev
            old_ev.set()
            old_th = self._thread
            new_ev = threading.Event()
            self._stop_ev = new_ev
            self._active = True
            self._label = clean_lbl
            self._total_seconds = total_s
            self._end_mono = time.monotonic() + total_s
            self._auto_minimize = bool(auto_minimize)
            self._suppressed_alerts = 0
            self._last_nudge_mono = 0.0

        if old_th is not None and old_th is not threading.current_thread() and old_th.is_alive():
            old_th.join(timeout=0.5)

        th = threading.Thread(target=self._run_loop, args=(new_ev,), name="JarvisFocusShield", daemon=True)
        with self._lock:
            self._thread = th
        th.start()
        self._emit_tick(True, clean_lbl, total_s, total_s)
        self._emit_event("started", clean_lbl, f"{clean_lbl} Focus Shield started for {mins} minute(s).")
        return self.status()

    def extend(self, minutes: int = 10) -> Tuple[bool, Dict[str, object]]:
        add_s = max(1, min(120, int(minutes or 10))) * 60
        with self._lock:
            if not self._active:
                return False, self.status()
            self._end_mono += add_s
            self._total_seconds += add_s
            lbl = self._label
            rem = max(0, int(round(self._end_mono - time.monotonic())))
            tot = self._total_seconds
        self._emit_tick(True, lbl, rem, tot)
        return True, self.status()

    def stop(self, reason: str = "user") -> Dict[str, object]:
        with self._lock:
            was = self._active
            lbl = self._label
            held = self._suppressed_alerts
            tot = self._total_seconds
            rem = max(0, int(round(self._end_mono - time.monotonic()))) if was else 0
            self._active = False
            ev = self._stop_ev
            th = self._thread
            self._thread = None
        ev.set()
        if th is not None and th is not threading.current_thread() and th.is_alive():
            th.join(timeout=0.5)
        if was:
            self._emit_tick(False, lbl, 0, tot)
            elapsed_m = max(0, (tot - rem) // 60)
            note = f" ({held} non-urgent notification(s) silenced)" if held else ""
            self._emit_event(
                "stopped" if reason != "finished" else "finished",
                lbl,
                f"{lbl} Focus Shield finished ({elapsed_m}m completed){note}."
                if reason == "finished"
                else f"{lbl} Focus Shield stopped ({elapsed_m}m completed){note}.",
            )
        return {"was_active": was, "label": lbl, "suppressed_alerts": held}

    def _run_loop(self, stop_ev: threading.Event) -> None:
        check_counter = 0
        while not stop_ev.is_set():
            with self._lock:
                if not self._active:
                    return
                lbl = self._label
                tot = self._total_seconds
                rem = int(round(self._end_mono - time.monotonic()))
                auto_min = self._auto_minimize
                last_nudge = self._last_nudge_mono

            if rem <= 0:
                self.stop(reason="finished")
                return

            self._emit_tick(True, lbl, rem, tot)

            check_counter += 1
            if check_counter % 3 == 0:
                title, hwnd = _active_window_title_and_hwnd()
                if title and "j.a.r.v.i.s" not in title.lower():
                    m = _DEFAULT_DISTRACTOR_RE.search(title)
                    if m:
                        now = time.monotonic()
                        if auto_min and hwnd:
                            _minimize_hwnd(hwnd)
                        if (now - last_nudge) >= 45.0:
                            with self._lock:
                                self._last_nudge_mono = now
                            self._emit_event(
                                "nudge",
                                lbl,
                                f"Focus Shield active ({rem // 60}m left) — stay locked into {lbl}!",
                            )

            stop_ev.wait(1.0)


GLOBAL_FOCUS = FocusShieldEngine()
