"""
JARVIS - Global Double-Esc Emergency Kill Switch
Detects two distinct Escape taps within 0.45s anywhere on Windows (zero extra dependencies)
and immediately halts active autonomous tasks, live dictation, visual guides, and speech.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import platform
import threading
import time
from typing import Callable, Dict, List

_VK_ESCAPE = 0x1B
_POLL_INTERVAL_S = 0.025  # 40 Hz (~negligible CPU)
_DOUBLE_TAP_WINDOW_S = 0.45
_COOLDOWN_S = 0.60


class GlobalKillSwitch:
    """Global double-tap Escape watcher with named abort callbacks."""

    def __init__(self):
        self._lock = threading.Lock()
        self._callbacks: Dict[str, Callable[[str], None]] = {}
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_trigger = 0.0

    def register(self, name: str, callback: Callable[[str], None]) -> None:
        with self._lock:
            self._callbacks[str(name)] = callback

    def unregister(self, name: str) -> None:
        with self._lock:
            self._callbacks.pop(str(name), None)

    def trigger(self, reason: str = "double_esc") -> None:
        """Fires all registered abort handlers safely (rate-limited)."""
        now = time.monotonic()
        with self._lock:
            if (now - self._last_trigger) < _COOLDOWN_S:
                return
            self._last_trigger = now
            items: List[tuple[str, Callable[[str], None]]] = list(self._callbacks.items())

        print(f"[KillSwitch] Aborting active actions ({reason})...")
        for name, cb in items:
            try:
                cb(reason)
            except Exception as exc:
                print(f"[KillSwitch] Callback '{name}' error: {exc}")

    def start(self) -> bool:
        """Starts the global Double-Esc monitor thread (Windows only)."""
        if platform.system() != "Windows":
            return False
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return True
            self._stop_event = threading.Event()
            ev = self._stop_event
            th = threading.Thread(target=self._watch_loop, args=(ev,), name="JarvisKillSwitch", daemon=True)
            self._thread = th
        th.start()
        return True

    def stop(self) -> None:
        with self._lock:
            ev = self._stop_event
            th = self._thread
            self._thread = None
        ev.set()
        if th is not None and th is not threading.current_thread():
            th.join(timeout=0.5)

    def _watch_loop(self, stop_ev: threading.Event) -> None:
        import ctypes
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
        user32.GetAsyncKeyState.restype = ctypes.c_short

        was_down = False
        last_tap_t = 0.0

        while not stop_ev.is_set():
            try:
                is_down = bool(user32.GetAsyncKeyState(_VK_ESCAPE) & 0x8000)
                if is_down and not was_down:
                    now = time.monotonic()
                    if last_tap_t > 0.0 and (now - last_tap_t) <= _DOUBLE_TAP_WINDOW_S:
                        last_tap_t = 0.0
                        self.trigger("double_esc")
                    else:
                        last_tap_t = now
                was_down = is_down
            except Exception as exc:
                print(f"[KillSwitch] Poll error: {exc}")
                time.sleep(0.2)
                continue
            stop_ev.wait(_POLL_INTERVAL_S)


GLOBAL_KILL_SWITCH = GlobalKillSwitch()
