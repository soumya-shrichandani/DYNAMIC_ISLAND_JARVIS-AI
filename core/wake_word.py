"""
JARVIS - Wake Word & Attention State Engine
Manages autonomous awake/sleep states, voice trigger activations, and inactivity timeouts.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# =========================================================================================
"""

from __future__ import annotations

import re
import threading
import time
from typing import Callable, List, Optional


class WakeWordEngine:
    """Controls awake/sleep state machine, responding to 'Hey Jarvis' or vocal triggers."""

    # Leading wake phrases (used to strip the trigger prefix while awake or to wake from standby)
    _LEADING_WAKE_RE = re.compile(
        r"^(?:(?:hey|ok|okay|hi|hello|yo)\s+)?(?:jarv[aeiu]s[h]?|jarvice|javis|jervis)\b[,:\-!\s]*",
        re.IGNORECASE,
    )
    # Explicit greeting + assistant name (may wake from standby even mid-utterance)
    _EXPLICIT_WAKE_RE = re.compile(
        r"\b(?:hey|ok|okay|hi|hello|yo)\s+(?:jarv[aeiu]s[h]?|jarvice|javis|jervis)\b[,:\-!\s]*",
        re.IGNORECASE,
    )

    WAKE_TRIGGERS = [
        _LEADING_WAKE_RE.pattern,
        _EXPLICIT_WAKE_RE.pattern,
    ]

    SLEEP_TRIGGERS = [
        r"\bjarvis[,\s]+(?:go\s+to\s+sleep|sleep\s+mode|enter\s+standby)\b",
        r"^(?:please\s+|ok\s+|okay\s+)?(?:go\s+to\s+sleep[,\s]+jarvis|sleep\s+mode|enter\s+standby)[.!\s]*$",
        r"\benter\s+standby\b",
        r"\bgood\s*night[,\s]+jarvis\b",
    ]

    def __init__(self, timeout_seconds: float = 0.0):
        try:
            from config import load_config
            v_cfg = load_config().get("voice", {})
            self._wake_word_enabled = bool(v_cfg.get("wake_word_enabled", True))
        except Exception:
            self._wake_word_enabled = True

        # Stay always-awake by default so JARVIS never goes deaf after idle periods.
        # Only enters standby when explicitly commanded ('jarvis go to sleep' / 'enter standby').
        self.timeout_seconds = float(timeout_seconds)
        self._is_awake = True
        self._last_interaction_time = time.time()
        self._state_callbacks: List[Callable[[bool], None]] = []
        self._lock = threading.Lock()
        self._timer_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        if self.timeout_seconds > 0.0:
            self._init_timer()

    def add_state_callback(self, cb: Callable[[bool], None]) -> None:
        """Register listener for awake (True) / sleep (False) state changes."""
        with self._lock:
            self._state_callbacks.append(cb)

    @property
    def is_awake(self) -> bool:
        with self._lock:
            return self._is_awake

    # =========================================================================================
    # >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
    # =========================================================================================

    def wake(self, reason: str = "vocal_trigger") -> None:
        """Awakens JARVIS into active listening mode."""
        with self._lock:
            changed = not self._is_awake
            self._is_awake = True
            self._last_interaction_time = time.time()
        if changed:
            self._notify_state(True)

    def sleep(self, reason: str = "timeout") -> None:
        """Puts JARVIS into low-power standby mode."""
        with self._lock:
            changed = self._is_awake
            self._is_awake = False
        if changed:
            self._notify_state(False)

    def touch(self) -> None:
        """Resets the inactivity auto-sleep countdown."""
        with self._lock:
            self._last_interaction_time = time.time()

    def process_utterance(self, text: str) -> tuple[bool, str]:
        """
        Analyzes spoken text against wake/sleep patterns.
        Returns: (is_command_active, stripped_clean_command)
        """
        clean = (text or "").strip().lower()
        if not clean:
            return False, ""

        # Check explicit assistant-targeted sleep triggers
        for pattern in self.SLEEP_TRIGGERS:
            if re.search(pattern, clean):
                self.sleep("vocal_command")
                return False, ""

        with self._lock:
            currently_awake = self._is_awake

        # Leading wake prefix (e.g. "hey jarvis open chrome", "jarvis, what time is it")
        lead_match = self._LEADING_WAKE_RE.match(clean)
        if lead_match:
            command_body = clean[lead_match.end():].strip(",. ")
            self.wake("trigger_word")
            return True, command_body

        # If already awake, preserve mid-sentence mentions like "who is jarvis" verbatim.
        if currently_awake:
            self.touch()
            return True, clean

        # While asleep, wake only on explicit greeting + assistant name (never bare "wake up",
        # "hey service", "hey travis", or questions like "who is jarvis").
        exp_match = self._EXPLICIT_WAKE_RE.search(clean)
        if exp_match:
            command_body = clean[exp_match.end():].strip(",. ")
            self.wake("trigger_word")
            return True, command_body

        if not self._wake_word_enabled:
            self.touch()
            return True, clean

        return False, ""

    def _notify_state(self, awake: bool) -> None:
        with self._lock:
            cbs = list(self._state_callbacks)
        for cb in cbs:
            try:
                cb(awake)
            except Exception as exc:
                print(f"[WakeWord] State callback error: {exc}")

    def _init_timer(self) -> None:
        """Inactivity monitor background thread (spawned only when timeout_seconds > 0)."""
        def _check_inactivity():
            while not self._stop_event.wait(3.0):
                with self._lock:
                    awake = self._is_awake
                    idle = time.time() - self._last_interaction_time
                if awake and idle > self.timeout_seconds:
                    self.sleep("inactivity_timeout")

        self._timer_thread = threading.Thread(target=_check_inactivity, daemon=True, name="WakeWordTimer")
        self._timer_thread.start()

    def shutdown(self) -> None:
        self._stop_event.set()


# Global Singleton instance
GLOBAL_WAKE = WakeWordEngine()
