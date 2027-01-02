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
_VK_MENU = 0x12    # Alt key
_VK_CONTROL = 0x11
_VK_SHIFT = 0x10
_VK_PAUSE = 0x13
_VK_Q = 0x51
_POLL_INTERVAL_S = 0.025  # 40 Hz (~negligible CPU)
_DOUBLE_TAP_WINDOW_S = 0.45
_COOLDOWN_S = 0.60


class GlobalKillSwitch:
    """
    Global emergency & speech kill switches:
      - Esc × 2 (within 0.45s): Full abort (autonomous tasks, dictation, guide, popup, speech)
      - Alt + Q or Pause/Break: Dedicated 1-tap Speech Kill Switch (instantly silences JARVIS)
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._callbacks: Dict[str, Callable[[str], None]] = {}
        self._speech_callbacks: Dict[str, Callable[[str], None]] = {}
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_trigger = 0.0
        self._last_speech_trigger = 0.0

    def register(self, name: str, callback: Callable[[str], None]) -> None:
        with self._lock:
            self._callbacks[str(name)] = callback

    def unregister(self, name: str) -> None:
        with self._lock:
            self._callbacks.pop(str(name), None)

    def register_speech_kill(self, name: str, callback: Callable[[str], None]) -> None:
        """Registers a fast 1-tap Speech Kill handler (Alt+Q / Pause) to silence JARVIS immediately."""
        with self._lock:
            self._speech_callbacks[str(name)] = callback

    def trigger_speech_kill(self, reason: str = "alt_q") -> None:
        """Fires speech-only silence handlers without disrupting timers or apps."""
        now = time.monotonic()
        with self._lock:
            if (now - self._last_speech_trigger) < 0.35:
                return
            self._last_speech_trigger = now
            items: List[tuple[str, Callable[[str], None]]] = list(self._speech_callbacks.items())

        print(f"[KillSwitch] Silencing speech ({reason})...")
        for name, cb in items:
            try:
                cb(reason)
            except Exception as exc:
                print(f"[KillSwitch] Speech callback '{name}' error: {exc}")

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
        was_speech_down = False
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

                alt_down = bool(user32.GetAsyncKeyState(_VK_MENU) & 0x8000)
                ctrl_down = bool(user32.GetAsyncKeyState(_VK_CONTROL) & 0x8000)
                q_down = bool(user32.GetAsyncKeyState(_VK_Q) & 0x8000)
                pause_down = bool(user32.GetAsyncKeyState(_VK_PAUSE) & 0x8000)
                speech_down = (alt_down and q_down and not ctrl_down) or pause_down
                if speech_down and not was_speech_down:
                    self.trigger_speech_kill("pause_key" if pause_down else "alt_q")
                was_speech_down = speech_down
            except Exception as exc:
                print(f"[KillSwitch] Poll error: {exc}")
                time.sleep(0.2)
                continue
            stop_ev.wait(_POLL_INTERVAL_S)


GLOBAL_KILL_SWITCH = GlobalKillSwitch()
