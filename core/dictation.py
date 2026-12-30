"""
JARVIS - Live Voice Dictation Engine
Streams short finalized speech chunks straight into the focused application as you speak,
with smart spacing, punctuation voice commands, password-field refusal, and instant stop.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import re
import threading
from typing import Callable, List, Optional

from core import screenact

_STOP_PHRASES = frozenset({
    "stop dictation", "stop typing", "dictation off", "exit dictation",
    "end dictation", "turn off dictation", "disable dictation",
    "band karo dictation", "dictation band karo", "dictation band",
    "likhna band karo", "typing band karo", "bas itna hi",
})

_PUNCT_COMMANDS = {
    "comma": ",",
    "full stop": ".",
    "period": ".",
    "dot": ".",
    "question mark": "?",
    "exclamation mark": "!",
    "exclamation point": "!",
    "colon": ":",
    "semicolon": ";",
    "semi colon": ";",
    "dash": " -",
    "hyphen": "-",
    "open bracket": " (",
    "close bracket": ")",
}

_KEY_COMMANDS = {
    "new line": ("enter", 1),
    "next line": ("enter", 1),
    "line break": ("enter", 1),
    "press enter": ("enter", 1),
    "hit enter": ("enter", 1),
    "enter": ("enter", 1),
    "new paragraph": ("enter", 2),
    "backspace": ("backspace", 1),
    "delete character": ("backspace", 1),
    "delete last word": ("ctrl+backspace", 1),
    "scratch that": ("ctrl+backspace", 1),
    "undo": ("ctrl+z", 1),
    "undo that": ("ctrl+z", 1),
    "select all": ("ctrl+a", 1),
    "tab": ("tab", 1),
    "press tab": ("tab", 1),
    "space": ("space", 1),
}

_INLINE_PUNCT_REPLACEMENTS = (
    (re.compile(r"\s*\b(?:question mark)\b", re.IGNORECASE), "?"),
    (re.compile(r"\s*\b(?:exclamation mark|exclamation point)\b", re.IGNORECASE), "!"),
    (re.compile(r"\s*\b(?:full stop|period)\b", re.IGNORECASE), "."),
    (re.compile(r"\s*\bcomma\b", re.IGNORECASE), ","),
    (re.compile(r"\s*\bsemicolon\b", re.IGNORECASE), ";"),
    (re.compile(r"\s*\bnew paragraph\b", re.IGNORECASE), "\n\n"),
    (re.compile(r"\s*\b(?:new line|next line)\b", re.IGNORECASE), "\n"),
)


class DictationEngine:
    """Real-time chunked voice typing controller."""

    def __init__(self):
        self._lock = threading.Lock()
        self._active = False
        self._needs_space = False
        self._capitalize_next = True
        self._typed_chars = 0
        self._state_callbacks: List[Callable[[bool], None]] = []

    @property
    def active(self) -> bool:
        with self._lock:
            return self._active

    def add_state_callback(self, cb: Callable[[bool], None]) -> None:
        with self._lock:
            self._state_callbacks.append(cb)

    def _emit_state(self, is_active: bool) -> None:
        with self._lock:
            cbs = list(self._state_callbacks)
        for cb in cbs:
            try:
                cb(is_active)
            except Exception as exc:
                print(f"[Dictation] State callback error: {exc}")

    def start(self) -> bool:
        """Enables live dictation mode and tunes STTEngine for fast chunking."""
        with self._lock:
            if self._active:
                return False
            self._active = True
            self._needs_space = False
            self._capitalize_next = True
            self._typed_chars = 0
        try:
            from core.stt_engine import GLOBAL_STT
            GLOBAL_STT.set_dictation_mode(True)
        except Exception as exc:
            print(f"[Dictation] STT tune warning: {exc}")
        self._emit_state(True)
        return True

    def stop(self, reason: str = "user") -> int:
        """Disables live dictation mode and returns total characters typed."""
        with self._lock:
            if not self._active:
                return 0
            self._active = False
            total = self._typed_chars
        try:
            from core.stt_engine import GLOBAL_STT
            GLOBAL_STT.set_dictation_mode(False)
        except Exception as exc:
            print(f"[Dictation] STT restore warning: {exc}")
        print(f"[Dictation] Stopped ({reason}), typed {total} chars.")
        self._emit_state(False)
        return total

    def _format_spoken_chunk(self, text: str) -> str:
        clean = (text or "").strip()
        if not clean:
            return ""

        for pat, repl in _INLINE_PUNCT_REPLACEMENTS:
            clean = pat.sub(repl, clean)
        clean = re.sub(r"[ \t]+([,.;:?!])", r"\1", clean)
        clean = re.sub(r"[ \t]{2,}", " ", clean).strip(" ")
        if not clean:
            return ""

        with self._lock:
            cap = self._capitalize_next
            add_space = self._needs_space

        if cap and clean[0].isalpha():
            clean = clean[0].upper() + clean[1:]

        if clean[0] in ",.;:?!\n":
            out = clean
        elif add_space:
            out = " " + clean
        else:
            out = clean

        tail = clean.rstrip()
        with self._lock:
            self._needs_space = bool(tail) and not clean.endswith("\n")
            self._capitalize_next = bool(tail) and (clean.endswith("\n") or tail[-1] in ".?!")
        return out

    def handle_utterance(self, raw_text: str) -> Optional[str]:
        """
        Processes one spoken utterance while dictation mode is active.
        Returns a short status message for UI/logs, or None if not active.
        """
        if not self.active:
            return None

        low = (raw_text or "").strip().lower().rstrip(".,!?")
        if not low:
            return ""

        if low in _STOP_PHRASES:
            total = self.stop("voice_stop")
            return f"Dictation stopped — typed {total} characters."

        if low == "clear line":
            screenact.press("home")
            screenact.press("shift+end")
            res = screenact.press("backspace")
            with self._lock:
                self._needs_space = False
                self._capitalize_next = True
            return "Cleared line." if res.ok else f"Couldn't clear line: {res.error}"

        if low in _KEY_COMMANDS:
            combo, presses = _KEY_COMMANDS[low]
            res = screenact.press(combo, presses=presses)
            if combo == "enter":
                with self._lock:
                    self._needs_space = False
                    self._capitalize_next = True
            return f"Key: {combo}" if res.ok else f"Blocked ({res.error})"

        if low in _PUNCT_COMMANDS:
            punct = _PUNCT_COMMANDS[low]
            res = screenact.type_text(punct)
            if res.ok:
                with self._lock:
                    self._typed_chars += len(punct)
                    self._needs_space = True
                    self._capitalize_next = punct in (".", "?", "!")
                return f"Typed '{punct}'"
            return f"Blocked ({res.error})"

        formatted = self._format_spoken_chunk(raw_text)
        if not formatted:
            return ""

        res = screenact.type_text(formatted)
        if not res.ok:
            # Never auto-spam logs if Dynamic Island or a password box is focused.
            return f"Paused typing: {res.error}"

        with self._lock:
            self._typed_chars += len(formatted)
        return f"Typed: {formatted.strip()}"


GLOBAL_DICTATION = DictationEngine()
