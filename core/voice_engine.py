"""
JARVIS - Neural Voice Synthesis Engine
High-fidelity Microsoft Edge-TTS neural speech with Ryan/Andrew/Brian voices,
math/LaTeX-to-speech conversion, natural chunked pacing with breathing pauses,
and real-time audio amplitude streaming.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# =========================================================================================
"""

from __future__ import annotations

import asyncio
import queue
import re
import threading
import time
from typing import Callable, List, Optional

import numpy as np

try:
    import edge_tts
    HAVE_EDGE_TTS = True
except ImportError:
    HAVE_EDGE_TTS = False

try:
    import miniaudio
    HAVE_MINIAUDIO = True
except ImportError:
    HAVE_MINIAUDIO = False

try:
    import sounddevice as sd
    HAVE_SOUNDDEVICE = True
except ImportError:
    HAVE_SOUNDDEVICE = False

try:
    import pyttsx3
    HAVE_PYTTSX3 = True
except ImportError:
    HAVE_PYTTSX3 = False


# Math cue words used to gently slow delivery so equations sound clear, never rushed
_MATH_SPEECH_CUES = (
    "equals", "squared", "cubed", "square root", "cube root", "root of",
    "to the power of", "divided by", "plus or minus", "not equal to",
    "less than or equal", "greater than or equal", "approximately",
    "integral of", "sum of", "infinity", "partial derivative", " over ",
)

_LATEX_WORDS = {
    r"\times": " times ",
    r"\cdot": " times ",
    r"\div": " divided by ",
    r"\pm": " plus or minus ",
    r"\mp": " minus or plus ",
    r"\leq": " less than or equal to ",
    r"\le": " less than or equal to ",
    r"\geq": " greater than or equal to ",
    r"\ge": " greater than or equal to ",
    r"\neq": " not equal to ",
    r"\ne": " not equal to ",
    r"\approx": " approximately ",
    r"\equiv": " is equivalent to ",
    r"\propto": " is proportional to ",
    r"\infty": " infinity ",
    r"\implies": " implies ",
    r"\Rightarrow": " implies ",
    r"\iff": " if and only if ",
    r"\Leftrightarrow": " if and only if ",
    r"\rightarrow": " goes to ",
    r"\to": " goes to ",
    r"\leftarrow": " from ",
    r"\sum": " sum of ",
    r"\prod": " product of ",
    r"\int": " integral of ",
    r"\iint": " double integral of ",
    r"\lim": " limit ",
    r"\partial": " partial derivative ",
    r"\nabla": " del ",
    r"\in": " in ",
    r"\notin": " not in ",
    r"\subset": " is a subset of ",
    r"\subseteq": " is a subset of ",
    r"\cup": " union ",
    r"\cap": " intersection ",
    r"\forall": " for all ",
    r"\exists": " there exists ",
    r"\therefore": " therefore ",
    r"\because": " because ",
    r"\degree": " degrees ",
    r"\circ": " degrees ",
    r"\angle": " angle ",
    r"\triangle": " triangle ",
    r"\perp": " perpendicular to ",
    r"\parallel": " parallel to ",
    r"\pi": " pi ",
    r"\theta": " theta ",
    r"\alpha": " alpha ",
    r"\beta": " beta ",
    r"\gamma": " gamma ",
    r"\delta": " delta ",
    r"\Delta": " delta ",
    r"\lambda": " lambda ",
    r"\mu": " mu ",
    r"\sigma": " sigma ",
    r"\Sigma": " sigma ",
    r"\omega": " omega ",
    r"\Omega": " omega ",
    r"\phi": " phi ",
    r"\Phi": " phi ",
    r"\psi": " psi ",
    r"\epsilon": " epsilon ",
    r"\varepsilon": " epsilon ",
    r"\rho": " rho ",
    r"\tau": " tau ",
    r"\sin": " sine ",
    r"\cos": " cosine ",
    r"\tan": " tangent ",
    r"\cot": " cotangent ",
    r"\sec": " secant ",
    r"\csc": " cosecant ",
    r"\log": " log ",
    r"\ln": " natural log ",
    r"\exp": " e to the power of ",
    r"\left": " ",
    r"\right": " ",
    r"\quad": ", ",
    r"\qquad": ", ",
}

_UNICODE_MATH_MAP = {
    "²": " squared ",
    "³": " cubed ",
    "⁴": " to the power of 4 ",
    "×": " times ",
    "÷": " divided by ",
    "±": " plus or minus ",
    "∓": " minus or plus ",
    "≤": " less than or equal to ",
    "≥": " greater than or equal to ",
    "≠": " not equal to ",
    "≈": " approximately ",
    "≡": " is equivalent to ",
    "∝": " is proportional to ",
    "∞": " infinity ",
    "√": " square root of ",
    "∛": " cube root of ",
    "∑": " sum of ",
    "∫": " integral of ",
    "∂": " partial derivative ",
    "∇": " del ",
    "π": " pi ",
    "θ": " theta ",
    "α": " alpha ",
    "β": " beta ",
    "γ": " gamma ",
    "δ": " delta ",
    "Δ": " delta ",
    "λ": " lambda ",
    "μ": " mu ",
    "σ": " sigma ",
    "ω": " omega ",
    "Ω": " omega ",
    "φ": " phi ",
    "ε": " epsilon ",
    "ρ": " rho ",
    "τ": " tau ",
    "°": " degrees ",
    "⇒": " implies ",
    "→": " goes to ",
    "←": " from ",
    "⇔": " if and only if ",
    "∈": " in ",
    "∉": " not in ",
    "∴": " therefore ",
    "∵": " because ",
    "−": " minus ",
    "–": " minus ",
}


def _find_braced_group(s: str, start: int) -> Optional[tuple[str, int]]:
    """Extracts {...} starting at s[start] == '{', handling nested braces cleanly."""
    if start >= len(s) or s[start] != "{":
        return None
    depth = 0
    for i in range(start, len(s)):
        if s[i] == "{":
            depth += 1
        elif s[i] == "}":
            depth -= 1
            if depth == 0:
                return s[start + 1 : i], i + 1
    return None


def _replace_latex_frac_and_sqrt(text: str) -> str:
    """Iteratively converts nested \\frac{a}{b} and \\sqrt[n]{x} into spoken English."""
    out = text
    for _ in range(5):
        changed = False
        m = re.search(r"\\[dt]?frac\s*\{", out)
        if m:
            g1 = _find_braced_group(out, m.end() - 1)
            if g1:
                num, after_num = g1
                j = after_num
                while j < len(out) and out[j].isspace():
                    j += 1
                g2 = _find_braced_group(out, j)
                if g2:
                    den, after_den = g2
                    out = out[: m.start()] + f" {num} over {den} " + out[after_den:]
                    changed = True
        m_sq = re.search(r"\\sqrt\s*(?:\[([^\]]+)\])?\s*\{", out)
        if m_sq:
            g = _find_braced_group(out, m_sq.end() - 1)
            if g:
                body, after = g
                root_n = (m_sq.group(1) or "").strip()
                prefix = "cube root of" if root_n == "3" else (f"{root_n}th root of" if root_n else "square root of")
                out = out[: m_sq.start()] + f" {prefix} {body} " + out[after:]
                changed = True
        if not changed:
            break
    return out


def latex_math_to_speech(text: str) -> str:
    """
    Converts LaTeX blocks ($...$, $$...$$, \\(...\\), \\[...\\]), fractions, powers,
    Greek letters, and math symbols into smooth, natural spoken phrasing.
    Never lets Edge-TTS read raw '$', '\\frac', '^', '_', or 'asterisk' out loud.
    """
    if not text:
        return ""

    s = text

    # 1. Strip display/inline math delimiters cleanly (paired $$...$$, \[...\], \(...\), $...$)
    s = re.sub(r"\$\$(.*?)\$\$", r" \1 ", s, flags=re.DOTALL)
    s = re.sub(r"\\\[(.*?)\\\]", r" \1 ", s, flags=re.DOTALL)
    s = re.sub(r"\\\((.*?)\\\)", r" \1 ", s, flags=re.DOTALL)
    # Paired inline $...$ (avoid swallowing two separate prices like "$5 and $10" -> check non-pure-price start)
    s = re.sub(r"\$(?!\d+(?:[.,]\d+)?\s+(?:and|or|to|for|is|was|per)\b)([^$\n]+?)\$", r" \1 ", s)

    # 2. Standalone currency like $100 -> "100 dollars" before stripping any leftover '$'
    s = re.sub(r"\$(\d+(?:,\d{3})*(?:\.\d+)?)", r"\1 dollars", s)
    s = s.replace("$", " ")

    # 3. Handle \frac, \sqrt, and text/style wrappers
    s = _replace_latex_frac_and_sqrt(s)
    for _ in range(3):
        prev = s
        s = re.sub(r"\\(?:text|mathrm|mathbf|mathit|mathbb|operatorname|overline|underline|vec|hat|bar)\s*\{([^{}]*)\}", r" \1 ", s)
        if s == prev:
            break

    # 4. Handle small LaTeX spacing escapes
    s = re.sub(r"\\[,;:! ]", " ", s)

    # 5. Replace LaTeX commands longest-first so \leq isn't truncated by \le
    for cmd in sorted(_LATEX_WORDS.keys(), key=len, reverse=True):
        s = re.sub(re.escape(cmd) + r"(?![a-zA-Z])", _LATEX_WORDS[cmd], s)

    # 6. Replace Unicode math characters
    for ch, spoken in _UNICODE_MATH_MAP.items():
        if ch in s:
            s = s.replace(ch, spoken)

    # 7. Powers & subscripts (e.g. x^2, (a+b)^3, x^{n+1}, x_1, a_{ij})
    s = re.sub(r"\^\s*\{?\s*\\circ\s*\}?", " degrees ", s)
    s = re.sub(r"\^\s*\{?\s*2\s*\}?(?![0-9])", " squared ", s)
    s = re.sub(r"\^\s*\{?\s*3\s*\}?(?![0-9])", " cubed ", s)
    s = re.sub(r"\^\s*\{([^{}]+)\}", r" to the power of \1 ", s)
    s = re.sub(r"\^\s*([a-zA-Z0-9+\-]+)", r" to the power of \1 ", s)
    s = re.sub(r"_\s*\{([^{}]+)\}", r" sub \1 ", s)
    s = re.sub(r"(?<=[a-zA-Z0-9])_([0-9]+|[a-zA-Z])(?![a-zA-Z0-9])", r" sub \1 ", s)

    # 8. Common ASCII math comparisons & operators
    s = s.replace("<=", " less than or equal to ")
    s = s.replace(">=", " greater than or equal to ")
    s = s.replace("!=", " not equal to ")
    s = s.replace("==", " equals ")
    s = re.sub(r"(?<=[\w\)\s])=(?=[\w\(\s\-+])", " equals ", s)
    s = s.replace("=", " equals ")
    s = re.sub(r"(?<=[a-zA-Z0-9\)])\s*\*\s*(?=[a-zA-Z0-9\(])", " times ", s)
    s = re.sub(r"(?<=[a-zA-Z0-9\)])\s+-\s+(?=[a-zA-Z0-9\(])", " minus ", s)
    # Leading negative sign before digit/var inside math expressions (start of string, after math operator/paren/equals/comma/over)
    s = re.sub(r"(?:^|(?<=equals\s)|(?<=over\s)|(?<=of\s)|(?<=[(,]))-(?=[a-zA-Z0-9])", "negative ", s)
    s = re.sub(r"(?<=\s)-(?=\d)", "negative ", s)
    # Numeric/simple variable/parenthesized fractions like 3/4, a/b, (c + d)/2
    # (skip dates like 12/25/2026, 24/7, URLs/paths, and common slash abbreviations like I/O, N/A, w/o).
    s = re.sub(r"\)\s*/\s*(\(?[a-zA-Z0-9]+\)?)", r") over \1", s)
    s = re.sub(r"(?<![A-Za-z0-9:/\\])(\d+)\s*/\s*(\d+)(?![A-Za-z0-9/\\])", lambda m: f"{m.group(1)}/{m.group(2)}" if m.group(1) == "24" and m.group(2) == "7" else f"{m.group(1)} over {m.group(2)}", s)
    _SLASH_ABBREVS = {
        ("i", "o"), ("n", "a"), ("a", "b"), ("w", "o"),
        ("c", "o"), ("r", "w"), ("y", "n"), ("m", "f"), ("b", "w"),
    }
    def _replace_var_frac(m: re.Match) -> str:
        pair = (m.group(1).lower(), m.group(2).lower())
        if pair in _SLASH_ABBREVS:
            return m.group(0)
        return f"{m.group(1)} over {m.group(2)}"
    s = re.sub(r"(?<![A-Za-z0-9:/\\])\b([a-zA-Z])\s*/\s*([a-zA-Z])\b(?![/\\])", _replace_var_frac, s)

    # Clean leftover braces from LaTeX
    s = s.replace("{", " ").replace("}", " ")
    return s


def normalize_text_for_speech(text: str) -> str:
    """
    Cleans and expands text so the neural voice speaks like a natural, fluent human.
    Converts LaTeX/math formulas to natural spoken phrasing and eliminates robotic
    character spelling of symbols, markdown, acronyms, underscores, and URLs.
    """
    if not text:
        return ""

    # 1. Remove internal reasoning / thinking tags
    clean = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)

    # 2. Remove markdown code blocks completely
    clean = re.sub(r"```.*?```", " Dropped that code right on your screen for you. ", clean, flags=re.DOTALL)
    clean = re.sub(r"`([^`]+)`", r"\1", clean)

    # 3. Preserve natural pauses for line breaks, bullets, and numbered steps
    clean = re.sub(r"(?m)^\s*[-*•]\s+", ". ", clean)
    clean = re.sub(r"(?m)^\s*(\d+)\.\s+", r". Step \1, ", clean)
    clean = re.sub(r"\n{2,}", ". ", clean)
    clean = re.sub(r"\n", ". ", clean)

    # 4. Fix URLs, paths, and slash abbreviations BEFORE math '/' and '\' conversions
    clean = re.sub(r"http[s]?://\S+", "web link", clean)
    clean = re.sub(r"[A-Za-z]:[\\/][^\s,;\"'<>|]+", "that file", clean)
    clean = re.sub(r"(?<![A-Za-z0-9_])/(?:[A-Za-z0-9._-]+/)+[A-Za-z0-9._-]+", "that path", clean)
    clean = re.sub(r"\b24\s*/\s*7\b", "24 7", clean)
    clean = re.sub(r"\bI\s*/\s*O\b", "I O", clean)
    clean = re.sub(r"\bN\s*/\s*A\b", "N A", clean, flags=re.IGNORECASE)
    clean = re.sub(r"\bA\s*/\s*B\b", "A B", clean)
    clean = re.sub(r"\bw\s*/\s*o\b", "without", clean, flags=re.IGNORECASE)
    clean = re.sub(r"\bc\s*/\s*o\b", "care of", clean, flags=re.IGNORECASE)
    clean = re.sub(r"\bR\s*/\s*W\b", "read write", clean, flags=re.IGNORECASE)
    clean = re.sub(r"\bY\s*/\s*N\b", "yes or no", clean, flags=re.IGNORECASE)
    clean = re.sub(r"\bM\s*/\s*F\b", "M F", clean, flags=re.IGNORECASE)
    clean = re.sub(r"\b(\d{1,2})/(\d{1,2})/(\d{2,4})\b", r"\1 \2 \3", clean)

    # 5. Convert LaTeX / math expressions & symbols into smooth spoken words
    clean = latex_math_to_speech(clean)

    # 6. Strip remaining markdown formatting characters
    clean = re.sub(r"[*#_~>\[\]\^]", " ", clean)

    # 7. Fix specific acronyms that robotic engines spell out
    clean = re.sub(r"\bJ\.A\.R\.V\.I\.S\.\b", "Jarvis", clean, flags=re.IGNORECASE)
    clean = re.sub(r"\bJ\.A\.R\.V\.I\.S\b", "Jarvis", clean, flags=re.IGNORECASE)
    clean = re.sub(r"\bJARVIS\b", "Jarvis", clean)
    clean = re.sub(r"\bUI\b", "interface", clean)
    clean = re.sub(r"\bHUD\b", "heads up display", clean)
    clean = re.sub(r"\bGB\b", "gigabytes", clean)
    clean = re.sub(r"\bMB\b", "megabytes", clean)
    clean = re.sub(r"\bKB\b", "kilobytes", clean)
    clean = re.sub(r"\bFPS\b", "frames per second", clean)
    clean = re.sub(r"\bURL\b", "web link", clean)
    clean = re.sub(r"\bAPI\b", "A P I", clean)

    # 8. Remaining technical punctuation (preserve timestamps like 3:15 PM!)
    clean = re.sub(r"%", " percent", clean)
    clean = re.sub(r"&", " and ", clean)
    clean = re.sub(r"@", " at ", clean)
    clean = re.sub(r"\+", " plus ", clean)
    clean = re.sub(r"/", ", ", clean)
    clean = re.sub(r"\\", " ", clean)
    clean = re.sub(r"[<>\|]", " ", clean)
    clean = re.sub(r"\s*;\s*", ", ", clean)
    clean = re.sub(r"(?<!\d):(?:\s+|$)", ", ", clean)
    clean = re.sub(r"\s*—\s*", ", ", clean)

    # 9. Smooth duplicate punctuation & excess whitespace
    clean = re.sub(r"(?:\.\s*){2,}", ". ", clean)
    clean = re.sub(r"(?:,\s*){2,}", ", ", clean)
    clean = re.sub(r"^\s*[.,]+\s*", "", clean)
    clean = re.sub(r"\s+([.,?!])", r"\1", clean)
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean


def split_speech_chunks(text: str, max_chars: int = 175) -> List[str]:
    """
    Breaks longer explanations into short, natural conversational chunks so Edge-TTS
    speaks with human rhythm and brief breathing pauses instead of flat monotone streaming.
    """
    if not text:
        return []
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    if not sentences:
        return [text.strip()]

    chunks: List[str] = []
    cur = ""
    for sent in sentences:
        sent_low = sent.lower()
        solo_prosody = sent.endswith("?") or any(cue in sent_low for cue in _MATH_SPEECH_CUES)
        if solo_prosody or len(sent) > max_chars:
            if cur:
                chunks.append(cur)
                cur = ""
            if len(sent) <= max_chars:
                chunks.append(sent)
                continue
            parts = [p.strip() for p in re.split(r",\s+", sent) if p.strip()]
            buf = ""
            for part in parts:
                cand = f"{buf}, {part}" if buf else part
                if len(cand) <= max_chars:
                    buf = cand
                else:
                    if buf:
                        chunks.append(buf)
                    buf = part
            if buf:
                chunks.append(buf)
        else:
            cand = f"{cur} {sent}" if cur else sent
            if len(cand) <= max_chars:
                cur = cand
            else:
                chunks.append(cur)
                cur = sent
    if cur:
        chunks.append(cur)
    return chunks


# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# =========================================================================================


class VoiceEngine:
    """High-fidelity voice engine delivering studio-grade expressive speech output."""

    # Curated warm, natural human voices (relaxed, buddy-like cadence)
    DEFAULT_VOICE = "en-US-AndrewNeural"
    DEFAULT_RATE = "+0%"
    DEFAULT_PITCH = "-1Hz"
    ALT_VOICES = {
        "buddy": "en-US-AndrewNeural",
        "friend": "en-US-BrianNeural",
        "chill": "en-US-BrianNeural",
        "christopher": "en-US-ChristopherNeural",
        "strong": "en-US-ChristopherNeural",
        "authority": "en-US-ChristopherNeural",
        "andrew": "en-US-AndrewNeural",
        "brian": "en-US-BrianNeural",
        "ryan": "en-GB-RyanNeural",
        "thomas": "en-GB-ThomasNeural",
        "british": "en-GB-RyanNeural",
        "british_male": "en-GB-RyanNeural",
        "british_female": "en-GB-SoniaNeural",
        "sonia": "en-GB-SoniaNeural",
        "american": "en-US-AndrewNeural",
        "american_male": "en-US-AndrewNeural",
        "guy": "en-US-GuyNeural",
        "steffan": "en-US-SteffanNeural",
        "american_calm": "en-US-BrianNeural",
        "aria": "en-US-AriaNeural",
        "female": "en-US-JennyNeural",
        "jenny": "en-US-JennyNeural",
        "neerja": "en-IN-NeerjaNeural",
        "indian": "en-IN-NeerjaNeural",
        "indian_female": "en-IN-NeerjaNeural",
        "prabhat": "en-IN-PrabhatNeural",
        "indian_male": "en-IN-PrabhatNeural",
        "william": "en-AU-WilliamNeural",
        "australian": "en-AU-WilliamNeural",
        "connor": "en-IE-ConnorNeural",
        "irish": "en-IE-ConnorNeural"
    }

    @classmethod
    def get_available_voices(cls) -> List[tuple[str, str]]:
        return [
            ("Andrew (Warm Best-Buddy Male — Recommended)", "en-US-AndrewNeural"),
            ("Brian (Chill Natural Friend Male)", "en-US-BrianNeural"),
            ("Guy (Casual Conversational Male)", "en-US-GuyNeural"),
            ("Prabhat (Natural Indian Male)", "en-IN-PrabhatNeural"),
            ("Ryan (Warm British Male)", "en-GB-RyanNeural"),
            ("Jenny (Friendly Natural Female)", "en-US-JennyNeural"),
            ("Neerja (Natural Indian Female)", "en-IN-NeerjaNeural"),
            ("Christopher (Strong Authoritative Male)", "en-US-ChristopherNeural"),
            ("Thomas (British Calm Male)", "en-GB-ThomasNeural"),
            ("Steffan (Deep Calm Male)", "en-US-SteffanNeural"),
            ("Sonia (British Female)", "en-GB-SoniaNeural"),
            ("Aria (American Female)", "en-US-AriaNeural"),
            ("William (Australian Male)", "en-AU-WilliamNeural"),
            ("Connor (Irish Male)", "en-IE-ConnorNeural")
        ]

    def __init__(self, voice_name: str = DEFAULT_VOICE):
        self._voice_name = voice_name
        self._rate = self.DEFAULT_RATE
        self._pitch = self.DEFAULT_PITCH
        self._provider = "edgetts" if HAVE_EDGE_TTS else "pyttsx3"
        try:
            from config import load_config
            v_cfg = load_config().get("voice", {})
            cfg_voice = v_cfg.get("edge_voice")
            if cfg_voice:
                self._voice_name = self.ALT_VOICES.get(cfg_voice, cfg_voice)
            cfg_provider = v_cfg.get("tts_provider")
            if cfg_provider:
                self._provider = cfg_provider.lower()
            if v_cfg.get("edge_rate"):
                self._rate = str(v_cfg["edge_rate"])
            if v_cfg.get("edge_pitch"):
                self._pitch = str(v_cfg["edge_pitch"])
        except Exception:
            pass

        self._speech_queue: queue.Queue = queue.Queue()
        self._is_speaking = False
        self._stop_gen = 0
        self._active_cancel: Optional[threading.Event] = None
        self._active_pyttsx3 = None
        self._speaking_callbacks: List[Callable[[bool], None]] = []
        self._viseme_callbacks: List[Callable[[float], None]] = []
        self._lock = threading.Lock()
        self._worker_thread = threading.Thread(target=self._speech_worker, daemon=True, name="JarvisVoice")
        self._worker_thread.start()

    @property
    def is_speaking(self) -> bool:
        with self._lock:
            return self._is_speaking

    def set_voice(self, voice_name: str) -> None:
        """Sets Edge-TTS voice identifier."""
        with self._lock:
            self._voice_name = self.ALT_VOICES.get(voice_name, voice_name)

    def set_provider(self, provider: str) -> None:
        with self._lock:
            self._provider = provider.lower()

    def add_speaking_callback(self, cb: Callable[[bool], None]) -> None:
        with self._lock:
            self._speaking_callbacks.append(cb)

    def add_viseme_callback(self, cb: Callable[[float], None]) -> None:
        with self._lock:
            self._viseme_callbacks.append(cb)

    def _notify_speaking(self, active: bool) -> None:
        with self._lock:
            self._is_speaking = bool(active)
            cbs = list(self._speaking_callbacks)
        for cb in cbs:
            try:
                cb(active)
            except Exception as exc:
                print(f"[VoiceEngine] Speaking callback error: {exc}")

    def _notify_viseme(self, level: float) -> None:
        with self._lock:
            cbs = list(self._viseme_callbacks)
        for cb in cbs:
            try:
                cb(level)
            except Exception:
                pass

    def stop(self) -> None:
        """Stops current audio playback cleanly without nuking unrelated PortAudio streams."""
        with self._lock:
            self._stop_gen += 1
            active_cancel = self._active_cancel
            active_pyttsx3 = self._active_pyttsx3
            if active_cancel is not None:
                active_cancel.set()

        while True:
            try:
                _text, _gen, ev = self._speech_queue.get_nowait()
                ev.set()
                self._speech_queue.task_done()
            except queue.Empty:
                break

        if active_pyttsx3 is not None:
            try:
                active_pyttsx3.stop()
            except Exception:
                pass

        self._notify_speaking(False)
        self._notify_viseme(0.0)

    def speak(self, text: str, priority: bool = False) -> None:
        """Enqueues an utterance for speech synthesis."""
        clean = normalize_text_for_speech(text)
        if not clean:
            return
        if priority:
            self.stop()
        with self._lock:
            gen = self._stop_gen
        self._speech_queue.put((clean, gen, threading.Event()))

    def _speech_worker(self) -> None:
        """Continuous consumer thread delivering speech with real-time waveform audio streaming."""
        while True:
            text, gen, cancel_ev = self._speech_queue.get()
            with self._lock:
                stale = (gen != self._stop_gen) or cancel_ev.is_set()
                if not stale:
                    self._active_cancel = cancel_ev
            if stale:
                self._speech_queue.task_done()
                continue

            self._notify_speaking(True)
            try:
                with self._lock:
                    provider = self._provider
                if provider == "edgetts" and HAVE_EDGE_TTS and HAVE_MINIAUDIO and HAVE_SOUNDDEVICE:
                    success = self._speak_edge_stream(text, cancel_ev)
                    if not success and not cancel_ev.is_set():
                        time.sleep(0.2)
                        if not cancel_ev.is_set():
                            success = self._speak_edge_stream(text, cancel_ev)
                    if not success and not cancel_ev.is_set():
                        self._speak_pyttsx3(text, cancel_ev)
                elif not cancel_ev.is_set():
                    self._speak_pyttsx3(text, cancel_ev)
            except Exception as exc:
                print(f"[VoiceEngine] Synthesis error: {exc}")
                if not cancel_ev.is_set():
                    try:
                        self._speak_pyttsx3(text, cancel_ev)
                    except Exception:
                        pass
            finally:
                with self._lock:
                    if self._active_cancel is cancel_ev:
                        self._active_cancel = None
                self._notify_speaking(False)
                self._notify_viseme(0.0)
                self._speech_queue.task_done()

    def _chunk_prosody(self, chunk: str, idx: int) -> tuple[str, str, float]:
        """Returns (rate, pitch, trailing_pause_sec) for natural expressive delivery."""
        low = chunk.lower()
        is_math = any(cue in low for cue in _MATH_SPEECH_CUES)
        is_question = chunk.rstrip().endswith("?")

        if is_math:
            return ("-7%", "+0Hz", 0.28)
        if is_question:
            return ("+1%", "+2Hz", 0.20)
        pitches = ("-1Hz", "+1Hz", "-2Hz", "+0Hz")
        rates = (self._rate, "+2%", "-2%", self._rate)
        return (rates[idx % len(rates)], pitches[idx % len(pitches)], 0.16)

    def _synthesize_edge_chunk(self, text: str, rate: str, pitch: str) -> tuple[Optional[np.ndarray], int]:
        """Fetches & decodes one Edge-TTS phrase chunk into mono float32 PCM samples."""
        with self._lock:
            voice_name = self._voice_name

        async def _fetch():
            comm = edge_tts.Communicate(
                text,
                voice_name,
                rate=rate,
                pitch=pitch,
            )
            buf = bytearray()
            async for chunk in comm.stream():
                if chunk["type"] == "audio":
                    buf.extend(chunk["data"])
            return bytes(buf)

        loop = asyncio.new_event_loop()
        try:
            mp3_bytes = loop.run_until_complete(asyncio.wait_for(_fetch(), timeout=12.0))
        finally:
            loop.close()

        if not mp3_bytes:
            return None, 0

        decoded = miniaudio.decode(
            mp3_bytes,
            output_format=miniaudio.SampleFormat.FLOAT32,
            nchannels=1,
        )
        samples = np.array(decoded.samples, dtype=np.float32)
        if len(samples) == 0:
            return None, 0
        return samples, int(decoded.sample_rate)

    def _speak_edge_stream(self, text: str, cancel_ev: threading.Event) -> bool:
        """
        Fast, seamless Edge-TTS playback:
        - Short replies (<= 190 chars) are synthesized in ONE call for silky human prosody & zero seams.
        - Longer replies (> 190 chars) split into natural chunks and prefetch the next chunk concurrently
          while the current plays, eliminating inter-sentence dead air completely.
        """
        from concurrent.futures import ThreadPoolExecutor

        try:
            chunks = [text] if len(text) <= 190 else split_speech_chunks(text, max_chars=185)
            if not chunks:
                return False

            prosodies = [
                (self._rate or "+0%", self._pitch or "-1Hz", 0.0)
                if len(chunks) == 1
                else self._chunk_prosody(c, i)
                for i, c in enumerate(chunks)
            ]
            out_stream = None
            stream_sr = 0
            chunk_size = 1024
            played_any = False

            pool = ThreadPoolExecutor(max_workers=2)
            pending = None
            try:
                r0, p0, _pause0 = prosodies[0]
                pending = pool.submit(self._synthesize_edge_chunk, chunks[0], r0, p0)
                for idx in range(len(chunks)):
                    if cancel_ev.is_set():
                        break
                    next_fut = None
                    if idx + 1 < len(chunks):
                        rn, pn, _pausen = prosodies[idx + 1]
                        next_fut = pool.submit(self._synthesize_edge_chunk, chunks[idx + 1], rn, pn)

                    samples, sr = pending.result(timeout=14.0)
                    pending = next_fut
                    if samples is None or cancel_ev.is_set():
                        continue

                    if out_stream is None or sr != stream_sr:
                        if out_stream is not None:
                            out_stream.close()
                        stream_sr = sr
                        out_stream = sd.OutputStream(
                            samplerate=stream_sr,
                            channels=1,
                            dtype="float32",
                            blocksize=chunk_size,
                        )
                        out_stream.start()

                    pos = 0
                    total = len(samples)
                    while pos < total and not cancel_ev.is_set():
                        blk = samples[pos : pos + chunk_size]
                        if len(blk) < chunk_size:
                            blk = np.pad(blk, (0, chunk_size - len(blk)))
                        rms = float(np.sqrt(np.mean(blk ** 2)))
                        self._notify_viseme(min(1.0, rms * 7.5))
                        out_stream.write(blk)
                        pos += chunk_size
                    played_any = True

                    pause_s = prosodies[idx][2]
                    if idx + 1 < len(chunks) and pause_s > 0 and not cancel_ev.is_set():
                        self._notify_viseme(0.0)
                        cancel_ev.wait(pause_s)
            finally:
                if pending is not None and not pending.done():
                    pending.cancel()
                pool.shutdown(wait=False, cancel_futures=True)
                if out_stream is not None:
                    try:
                        out_stream.stop()
                        out_stream.close()
                    except Exception:
                        pass

            self._notify_viseme(0.0)
            return played_any
        except Exception as exc:
            print(f"[VoiceEngine] Edge-TTS error: {exc}")
            return False

    def _speak_pyttsx3(self, text: str, cancel_ev: threading.Event) -> None:
        """Fallback local SAPI speech."""
        if not HAVE_PYTTSX3 or cancel_ev.is_set():
            return
        com_inited = False
        try:
            import pythoncom
            pythoncom.CoInitialize()
            com_inited = True
        except Exception:
            pass
        engine = None
        try:
            engine = pyttsx3.init()
            with self._lock:
                if cancel_ev.is_set():
                    return
                self._active_pyttsx3 = engine
            engine.setProperty("rate", 160)
            engine.setProperty("volume", 1.0)

            voices = engine.getProperty("voices")
            for v in voices:
                v_name = v.name.lower()
                if "george" in v_name or "david" in v_name or "mark" in v_name:
                    engine.setProperty("voice", v.id)
                    break

            words = text.split()
            duration = max(0.6, len(words) * 0.28)
            start_t = time.time()

            def _vis_sim():
                while time.time() - start_t < duration and not cancel_ev.is_set():
                    env = 0.3 + 0.7 * abs(np.sin((time.time() - start_t) * 9.0))
                    self._notify_viseme(float(env))
                    time.sleep(0.035)
                self._notify_viseme(0.0)

            threading.Thread(target=_vis_sim, daemon=True).start()
            if not cancel_ev.is_set():
                engine.say(text)
                engine.runAndWait()
        except Exception as exc:
            print(f"[VoiceEngine] pyttsx3 fallback error: {exc}")
        finally:
            with self._lock:
                if self._active_pyttsx3 is engine:
                    self._active_pyttsx3 = None
            if com_inited:
                try:
                    import pythoncom
                    pythoncom.CoUninitialize()
                except Exception:
                    pass


# Global Singleton instance
GLOBAL_VOICE = VoiceEngine()
