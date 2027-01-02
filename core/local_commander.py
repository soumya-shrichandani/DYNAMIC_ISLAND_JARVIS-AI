"""
JARVIS - Instant Local Command Dispatcher (Zero Network / Zero Lag)
Intercepts all operating system, file management, application control, volume, brightness,
hand gesture workstation, persistent memory, and power commands instantly without touching external networks or language models.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# =========================================================================================
"""

from __future__ import annotations

import os
import re
import threading
import time
from datetime import datetime
from typing import Callable, Dict, Optional, Tuple

from config import get_first_name
from core.action_registry import GLOBAL_REGISTRY, ToolExecutionResult
from core.memory_matrix import GLOBAL_MEMORY

_KEY_CACHE_LOCK = threading.Lock()
_KEY_CACHE_TS = 0.0
_KEY_CACHE_VAL = False
_KEY_CACHE_TTL_S = 15.0

_NEGATION_RE = re.compile(
    r"\b(?:don't|dont|do\s+not|not|never|shouldn't|shouldnt|can't|cant|cannot|won't|wont|wouldn't|wouldnt)\b",
    re.IGNORECASE,
)
_QUESTION_PREFIX_RE = re.compile(
    r"^(?:what(?:'s|\s+is|\s+are|\s+does|\s+did|\s+do)?|why|how(?:\s+to|\s+do|\s+does|\s+can)?|when|where|who|is|are|does|do|did|should|tell\s+me\s+about|define|meaning\s+of)\b",
    re.IGNORECASE,
)
_FILE_EXT_RE = re.compile(r"\.[a-z0-9]{1,6}\b", re.IGNORECASE)


def _has_llm_key() -> bool:
    """Cached check for whether a cloud or local LLM provider is configured."""
    global _KEY_CACHE_TS, _KEY_CACHE_VAL
    now = time.monotonic()
    with _KEY_CACHE_LOCK:
        if now - _KEY_CACHE_TS < _KEY_CACHE_TTL_S:
            return _KEY_CACHE_VAL
    val = False
    try:
        from config import load_config
        p_cfg = load_config().get("providers", {})
        prov = (p_cfg.get("llm_provider") or "gemini").lower()
        val = bool(
            p_cfg.get("gemini_api_key")
            or os.environ.get("GEMINI_API_KEY")
            or p_cfg.get(f"{prov}_api_key")
            or prov in ("ollama", "lm_studio")
        )
    except Exception:
        val = False
    with _KEY_CACHE_LOCK:
        _KEY_CACHE_TS = now
        _KEY_CACHE_VAL = val
    return val


def has_llm_key() -> bool:
    """Public helper used by JarvisEngine to prefer AI Brain online and fallback offline."""
    return _has_llm_key()


def _is_negated(text: str) -> bool:
    return bool(_NEGATION_RE.search(text))


def _is_question(raw_low: str, clean: str) -> bool:
    return raw_low.rstrip().endswith("?") or bool(_QUESTION_PREFIX_RE.match(clean))


def _display_name_case(raw_recipient: str) -> str:
    rec = (raw_recipient or "").strip()
    if not rec:
        return ""
    if "@" in rec:
        return rec
    if rec.islower() and all(part.isalpha() for part in rec.split()):
        return rec.title()
    return rec


def try_handle_local_command(
    text: str,
    tool_cb: Optional[Callable[[str, Dict, ToolExecutionResult], None]] = None
) -> Optional[Tuple[str, str, ToolExecutionResult]]:
    """
    Checks if user text matches an offline OS or hardware task.
    Returns: (spoken_reply, tool_name, ToolExecutionResult) or None if conversational inquiry.
    """
    if not text:
        return None

    raw = text.strip()
    low = raw.lower()

    # Normalize by stripping wake phrases and conversational filler prefixes
    clean_raw = re.sub(r"^(?:hey\s+|ok\s+|hi\s+|hello\s+)?jarvis\s*[,:\-]?\s*", "", raw, flags=re.IGNORECASE)
    clean_raw = re.sub(
        r"^(?:can\s+you\s+|could\s+you\s+|please\s+|would\s+you\s+|kindly\s+|i\s+want\s+you\s+to\s+|i\s+want\s+to\s+|just\s+)+",
        "",
        clean_raw,
        flags=re.IGNORECASE,
    ).strip()
    clean = clean_raw.lower().rstrip(".!").strip()
    if not clean:
        return None

    user_name = get_first_name()
    negated = _is_negated(clean)
    question = _is_question(low, clean)

    # ── 0. CREATOR & DEVELOPER IDENTITY (offline fast-path) ──────────────────────
    if any(p in clean for p in (
        "who made you", "who is your developer", "who is your creator",
        "who created you", "who is your father", "who is your dad",
        "who built you", "who designed you", "who programmed you"
    )):
        msg = "Soumya Shrichandani is my developer dad—he engineered my core systems, voice, and abilities from scratch."
        res = ToolExecutionResult(status="done", message=msg, data={"creator": "Soumya Shrichandani"})
        return (msg, "creator_identity", res)

    # ── 0b. OFFLINE GREETING FALLBACK (checked lazily only on exact greeting match) ──
    if clean in (
        "hi", "hello", "hey", "hii", "yo", "sup", "jarvis",
        "how are you", "how are you doing", "how r u", "whats up", "what's up", "kaise ho",
        "good morning", "morning", "good afternoon", "good evening", "good night",
        "thank you", "thanks", "thnx", "ty", "shukriya",
        "who are you", "what is your name", "what's your name",
    ) and not _has_llm_key():
        if clean in ("hi", "hello", "hey", "hii", "yo", "sup", "jarvis"):
            msg = f"Hey {user_name}, what are we getting into?"
            return (msg, "instant_chat", ToolExecutionResult(status="done", message=msg))
        if clean in ("how are you", "how are you doing", "how r u", "whats up", "what's up", "kaise ho"):
            msg = f"Running smooth and ready for anything, {user_name}. What's the plan?"
            return (msg, "instant_chat", ToolExecutionResult(status="done", message=msg))
        if clean in ("good morning", "morning", "good afternoon", "good evening", "good night"):
            msg = f"{clean.title()}, {user_name}! Ready whenever you are."
            return (msg, "instant_chat", ToolExecutionResult(status="done", message=msg))
        if clean in ("thank you", "thanks", "thnx", "ty", "shukriya"):
            msg = f"Anytime, {user_name}!"
            return (msg, "instant_chat", ToolExecutionResult(status="done", message=msg))
        if clean in ("who are you", "what is your name", "what's your name"):
            msg = "I'm Jarvis, your autonomous personal partner—created by my developer dad, Soumya Shrichandani."
            return (msg, "instant_chat", ToolExecutionResult(status="done", message=msg))

    # ── 1. SYSTEM POWER & SECURITY (anchored, rejects negations & questions) ─────
    if re.match(r"^(?:cancel|abort|stop)\s+(?:the\s+)?shutdown$", clean):
        res = GLOBAL_REGISTRY.execute_tool("computer_control", {"command": "cancel_shutdown"})
        if tool_cb:
            tool_cb("computer_control", {"command": "cancel_shutdown"}, res)
        return (res.message, "computer_control", res)

    if not negated and not question:
        shutdown_m = re.match(
            r"^(?:shutdown|shut\s+down|power\s+off|turn\s+off)(?:\s+(?:the\s+|my\s+)?(?:pc|computer|system|machine|laptop))?(?:\s+in\s+(\d+)\s*(?:seconds|secs|s))?$",
            clean,
        )
        if shutdown_m:
            delay = int(shutdown_m.group(1)) if shutdown_m.group(1) else 0
            res = GLOBAL_REGISTRY.execute_tool("computer_control", {"command": "shutdown", "delay_seconds": delay})
            if tool_cb:
                tool_cb("computer_control", {"command": "shutdown", "delay_seconds": delay}, res)
            return (res.message, "computer_control", res)

        if re.match(r"^(?:restart|reboot)(?:\s+(?:the\s+|my\s+)?(?:pc|computer|system|machine|laptop))?$", clean):
            res = GLOBAL_REGISTRY.execute_tool("computer_control", {"command": "restart"})
            if tool_cb:
                tool_cb("computer_control", {"command": "restart"}, res)
            return (res.message, "computer_control", res)

        if re.match(r"^lock(?:\s+(?:the\s+|my\s+)?(?:screen|pc|computer|workstation|system|laptop))?$", clean):
            res = GLOBAL_REGISTRY.execute_tool("computer_control", {"command": "lock_screen"})
            if tool_cb:
                tool_cb("computer_control", {"command": "lock_screen"}, res)
            return (res.message, "computer_control", res)

        if re.match(r"^(?:sleep|hibernate|put\s+(?:the\s+|my\s+)?(?:pc|computer|system|laptop)\s+to\s+sleep|pc\s+sleep|computer\s+sleep)$", clean):
            res = GLOBAL_REGISTRY.execute_tool("computer_control", {"command": "sleep"})
            if tool_cb:
                tool_cb("computer_control", {"command": "sleep"}, res)
            return (res.message, "computer_control", res)

        if re.match(r"^(?:log\s*off|sign\s*out|sign\s*off)(?:\s+(?:the\s+|my\s+)?(?:pc|computer|system|windows))?$", clean):
            res = GLOBAL_REGISTRY.execute_tool("computer_control", {"command": "logoff"})
            if tool_cb:
                tool_cb("computer_control", {"command": "logoff"}, res)
            return (res.message, "computer_control", res)

    # ── 2. AUDIO & VOLUME CONTROL ───────────────────────────────────────────────
    if re.match(r"^(?:what(?:'s|\s+is)\s+the\s+volume|current\s+volume|get\s+volume|check\s+volume)$", clean):
        res = GLOBAL_REGISTRY.execute_tool("computer_control", {"command": "get_volume"})
        if tool_cb:
            tool_cb("computer_control", {"command": "get_volume"}, res)
        return (res.message, "computer_control", res)

    if not negated and not question:
        vol_num_match = re.match(r"^(?:set\s+)?(?:the\s+)?(?:volume|sound)\s+(?:to\s+)?(\d{1,3})\s*%?$", clean)
        if vol_num_match:
            val = max(0, min(100, int(vol_num_match.group(1))))
            res = GLOBAL_REGISTRY.execute_tool("computer_control", {"command": "set_volume", "value": val})
            if tool_cb:
                tool_cb("computer_control", {"command": "set_volume", "value": val}, res)
            return (res.message, "computer_control", res)

        if re.match(r"^(?:volume\s+up|increase\s+(?:the\s+)?volume|raise\s+(?:the\s+)?volume|turn\s+(?:up\s+(?:the\s+)?volume|(?:the\s+)?volume\s+up)|louder)$", clean):
            res = GLOBAL_REGISTRY.execute_tool("computer_control", {"command": "volume_up"})
            if tool_cb:
                tool_cb("computer_control", {"command": "volume_up"}, res)
            return (res.message, "computer_control", res)

        if re.match(r"^(?:volume\s+down|decrease\s+(?:the\s+)?volume|lower\s+(?:the\s+)?volume|turn\s+(?:down\s+(?:the\s+)?volume|(?:the\s+)?volume\s+down)|quieter)$", clean):
            res = GLOBAL_REGISTRY.execute_tool("computer_control", {"command": "volume_down"})
            if tool_cb:
                tool_cb("computer_control", {"command": "volume_down"}, res)
            return (res.message, "computer_control", res)

        if re.search(r"^(?:unmute)(?:\s+(?:the\s+)?(?:audio|sound|volume|speakers?|pc|system))?$", clean):
            res = GLOBAL_REGISTRY.execute_tool("computer_control", {"command": "unmute"})
            if tool_cb:
                tool_cb("computer_control", {"command": "unmute"}, res)
            return (res.message, "computer_control", res)

        if re.search(r"^(?:\bmute\b)(?:\s+(?:the\s+)?(?:audio|sound|volume|speakers?|pc|system))?$", clean):
            res = GLOBAL_REGISTRY.execute_tool("computer_control", {"command": "mute"})
            if tool_cb:
                tool_cb("computer_control", {"command": "mute"}, res)
            return (res.message, "computer_control", res)

    # ── 3. DISPLAY BRIGHTNESS ───────────────────────────────────────────────────
    if re.match(r"^(?:what(?:'s|\s+is)\s+the\s+brightness|current\s+brightness|check\s+brightness|get\s+brightness)$", clean):
        res = GLOBAL_REGISTRY.execute_tool("computer_control", {"command": "get_brightness"})
        if tool_cb:
            tool_cb("computer_control", {"command": "get_brightness"}, res)
        return (res.message, "computer_control", res)

    if not negated and not question:
        bright_match = re.match(r"^(?:set\s+)?(?:the\s+)?brightness\s+(?:to\s+)?(\d{1,3})\s*%?$", clean)
        if bright_match:
            val = max(0, min(100, int(bright_match.group(1))))
            res = GLOBAL_REGISTRY.execute_tool("computer_control", {"command": "set_brightness", "value": val})
            if tool_cb:
                tool_cb("computer_control", {"command": "set_brightness", "value": val}, res)
            return (res.message, "computer_control", res)

        # ── 4. SCREENSHOTS, WEBCAM SNAPSHOT, BRIEFINGS & DESKTOP WINDOWS ────────
        if re.match(r"^(?:(?:take|capture|grab)\s+(?:a\s+|my\s+)?(?:screen\s*shot|screen|desktop)|screenshot)$", clean):
            res = GLOBAL_REGISTRY.execute_tool("computer_control", {"command": "take_screenshot"})
            if tool_cb:
                tool_cb("computer_control", {"command": "take_screenshot"}, res)
            return (res.message, "computer_control", res)

        if re.match(r"^(?:(?:take|capture|snap)\s+(?:an?\s+)?(?:optical\s+)?(?:webcam|camera)\s+(?:snapshot|photo|pic|picture)|(?:webcam|camera)\s+snapshot)$", clean):
            res = GLOBAL_REGISTRY.execute_tool(
                "screen_vision",
                {"source": "camera", "question": "Describe what you see in this webcam snapshot."},
            )
            if tool_cb:
                tool_cb("screen_vision", {"source": "camera"}, res)
            return (res.message, "screen_vision", res)

        if re.match(r"^(?:(?:generate|run|give\s+me|start|do)\s+(?:the\s+|my\s+)?)?(?:executive\s+|daily\s+)?morning\s+briefing$", clean):
            res = GLOBAL_REGISTRY.execute_tool("routines", {"routine_type": "morning_briefing"})
            if tool_cb:
                tool_cb("routines", {"routine_type": "morning_briefing"}, res)
            return (res.message, "routines", res)

        if any(p in clean for p in (
            "turn off startup news", "disable startup news", "stop startup news",
            "disable morning briefing", "turn off morning briefing", "off morning briefing",
            "subah ki khabre band", "khabre band kar", "news band kar", "startup news off",
        )):
            res = GLOBAL_REGISTRY.execute_tool("routines", {"routine_type": "disable_startup_briefing"})
            if tool_cb:
                tool_cb("routines", {"routine_type": "disable_startup_briefing"}, res)
            return (res.message, "routines", res)

        if any(p in clean for p in (
            "turn on startup news", "enable startup news", "enable morning briefing",
            "turn on morning briefing", "startup news on",
        )):
            res = GLOBAL_REGISTRY.execute_tool("routines", {"routine_type": "enable_startup_briefing"})
            if tool_cb:
                tool_cb("routines", {"routine_type": "enable_startup_briefing"}, res)
            return (res.message, "routines", res)

        # Offline Focus Shield & Custom Workflows
        if clean in ("stop focus", "stop focus mode", "end focus", "stop study mode", "end study mode", "focus off"):
            res = GLOBAL_REGISTRY.execute_tool("focus_shield", {"action": "stop"})
            if tool_cb:
                tool_cb("focus_shield", {"action": "stop"}, res)
            return (res.message, "focus_shield", res)

        focus_m = re.match(
            r"^(?:(?:start|set)\s+(?:a\s+)?(?:(?:focus|study|padhai)\s+(?:timer|mode|session)\s+(?:for\s+)?)?)?"
            r"(?:(?:focus|study|padhai|coding|deep\s*work)\s+(?:mode|timer|session|shield)?\s*(?:for\s+)?)?"
            r"(\d{1,3})\s*(?:min|mins|minute|minutes|m)\b(?:\s*(?:of\s+)?(?:study|coding|focus|padhai|deep\s*work)\s*(?:mode|timer|session|shield)?)?$"
            r"|^(?:start\s+)?(\d{1,3})\s*(?:min|mins|minute|minutes)\s*(?:of\s+)?(study|coding|focus|padhai|deep\s*work)\s*(?:mode|timer|session|shield)?$",
            clean,
        )
        if focus_m:
            raw_num = focus_m.group(1) or focus_m.group(2)
            mins = max(1, min(240, int(raw_num)))
            lbl_raw = focus_m.group(3) or (
                "Study" if ("study" in clean or "padhai" in clean)
                else ("Coding" if "coding" in clean else "Focus")
            )
            lbl = lbl_raw.strip().title()
            res = GLOBAL_REGISTRY.execute_tool("focus_shield", {"action": "start", "minutes": mins, "label": lbl})
            if tool_cb:
                tool_cb("focus_shield", {"action": "start", "minutes": mins, "label": lbl}, res)
            return (res.message, "focus_shield", res)

        from core.workflows import find_workflow
        wf_match = find_workflow(clean)
        if wf_match is not None:
            res = GLOBAL_REGISTRY.execute_tool("custom_workflow", {"action": "run", "name": clean})
            if tool_cb:
                tool_cb("custom_workflow", {"action": "run", "name": clean}, res)
            return (res.message, "custom_workflow", res)

        # Offline / fallback web image & structure popup
        img_m = re.match(
            r"^(?:(?:show|display|open|find|get|pull\s+up|fetch)(?:\s+me)?\s+)?(?:an?\s+|the\s+)?"
            r"(?:photo|image|pic|picture|diagram|molecular\s+structure|chemical\s+structure|structure)\s+(?:of|for)\s+(.+)$",
            clean,
        ) or re.match(
            r"^(?:(?:show|display|open|find|get)(?:\s+me)?\s+)?(.+?)\s+(?:ki|ka|ke)\s+"
            r"(?:photo|image|pic|picture|diagram|structure)(?:\s+dikha(?:o|de|do)?)?$",
            clean,
        ) or re.match(
            r"^(?:(?:show|display|open)(?:\s+me)?\s+)?(.+?)\s+"
            r"(?:photo|pic|picture|diagram|molecular\s+structure|chemical\s+structure)$",
            clean,
        )
        if img_m:
            img_q = re.sub(r"\s+(?:please|on\s+screen|dikhao|dikha\s+do|dikha)$", "", img_m.group(1)).strip(" ?!.")
            if img_q and img_q not in {"my", "a", "an", "the", "webcam", "camera", "screen", "this", "that", "it"}:
                res = GLOBAL_REGISTRY.execute_tool("show_image", {"query": img_q})
                if tool_cb:
                    tool_cb("show_image", {"query": img_q}, res)
                return (res.message, "show_image", res)

        if re.match(r"^(?:minimize\s+all(?:\s+windows)?|show\s+(?:the\s+)?desktop|hide\s+all\s+windows)$", clean):
            res = GLOBAL_REGISTRY.execute_tool("computer_control", {"command": "minimize_all"})
            if tool_cb:
                tool_cb("computer_control", {"command": "minimize_all"}, res)
            return (res.message, "computer_control", res)

        if re.match(r"^(?:restore\s+(?:all\s+)?windows|unminimize(?:\s+windows)?|show\s+(?:all\s+)?windows)$", clean):
            res = GLOBAL_REGISTRY.execute_tool("computer_control", {"command": "restore_windows"})
            if tool_cb:
                tool_cb("computer_control", {"command": "restore_windows"}, res)
            return (res.message, "computer_control", res)

        if re.match(r"^(?:empty|clean|clear)\s+(?:the\s+)?(?:recycle\s+bin|trash)$", clean):
            res = GLOBAL_REGISTRY.execute_tool("computer_control", {"command": "empty_recycle_bin"})
            if tool_cb:
                tool_cb("computer_control", {"command": "empty_recycle_bin"}, res)
            return (res.message, "computer_control", res)

        # ── 5. MEDIA CONTROLS & SONG PLAYBACK ───────────────────────────────────
        if re.match(r"^(?:play\s+music|pause\s+music|media\s+play|media\s+pause|toggle\s+music)$", clean):
            res = GLOBAL_REGISTRY.execute_tool("computer_control", {"command": "media_play_pause"})
            if tool_cb:
                tool_cb("computer_control", {"command": "media_play_pause"}, res)
            return (res.message, "computer_control", res)

        play_song_match = re.match(
            r"^(?:play\s+(?:the\s+)?(?:song|music|video|track)\s+(.+)|play\s+(.+?)\s+on\s+youtube|bajao\s+(.+))$",
            clean,
        )
        if play_song_match:
            song_query = next((g.strip() for g in play_song_match.groups() if g), "")
            vague_refs = {
                "music", "pause", "next", "previous", "this", "that", "it",
                "this song", "that song", "this track", "this video", "this one",
                "ye", "yeh", "ye gana", "yeh gana", "gaana", "gana", "song",
                "something", "anything", "some music", "a song",
            }
            if song_query and song_query not in vague_refs:
                res = GLOBAL_REGISTRY.execute_tool("media_player", {"action": "youtube", "query": song_query})
                if tool_cb:
                    tool_cb("media_player", {"action": "youtube", "query": song_query}, res)
                return (res.message, "media_player", res)

        if re.match(r"^(?:next\s+song|next\s+track|skip\s+(?:this\s+)?song)$", clean):
            res = GLOBAL_REGISTRY.execute_tool("computer_control", {"command": "media_next"})
            if tool_cb:
                tool_cb("computer_control", {"command": "media_next"}, res)
            return (res.message, "computer_control", res)

        if re.match(r"^(?:previous\s+song|previous\s+track|last\s+song)$", clean):
            res = GLOBAL_REGISTRY.execute_tool("computer_control", {"command": "media_prev"})
            if tool_cb:
                tool_cb("computer_control", {"command": "media_prev"}, res)
            return (res.message, "computer_control", res)

    # ── 6. TIME & DATE (anchored so "time in Tokyo" / "date of birth" go to LLM) ─
    if re.match(r"^(?:what(?:'s|\s+is)\s+the\s+time(?:\s+right\s+now)?|what\s+time\s+is\s+it(?:\s+right\s+now)?|current\s+time|tell\s+me\s+the\s+time)$", clean):
        time_str = datetime.now().strftime("%I:%M %p").lstrip("0")
        msg = f"It's {time_str}, {user_name}."
        res = ToolExecutionResult(status="done", message=msg)
        return (msg, "system_time", res)

    if re.match(r"^(?:what(?:'s|\s+is)\s+(?:the\s+|today'?s\s+)?date|today'?s\s+date|what\s+day\s+is\s+today|what\s+date\s+is\s+today)$", clean):
        date_str = datetime.now().strftime("%A, %B %d")
        msg = f"Today's {date_str}, {user_name}."
        res = ToolExecutionResult(status="done", message=msg)
        return (msg, "system_date", res)

    # ── 6b. LIVE WEATHER (avoid "temperature of water" physics questions) ───────
    weather_match = re.match(
        r"^(?:what(?:'s|\s+is)\s+the\s+)?(?:(?:weather|forecast)(?:\s+(?:like\s+)?(?:in|of|for|at)\s+([a-zA-Z\s]+))?|temperature\s+(?:in|at)\s+([a-zA-Z\s]+)|temperature\s+(?:outside|today|now|right\s+now))(?:\s+(?:today|now|right\s+now|currently|please))?$",
        clean,
    )
    if weather_match:
        city = (weather_match.group(1) or weather_match.group(2) or "").strip()
        city = re.sub(r"\b(?:today|now|right now|currently|please|outside)\b", "", city).strip()
        res = GLOBAL_REGISTRY.execute_tool("weather_report", {"city": city})
        if tool_cb:
            tool_cb("weather_report", {"city": city}, res)
        return (res.message, "weather_report", res)

    # ── 6c. SCREEN VISION & SCREEN INTERACTION (CLICK / SCROLL) ─────────────────
    if any(p in clean for p in (
        "what is on my screen", "what's on my screen", "whats on my screen",
        "what is on the screen", "what's on the screen", "whats on the screen",
        "see my screen", "see the screen", "look at my screen", "look at the screen",
        "read my screen", "read the screen", "describe my screen", "describe the screen",
        "check my screen", "scan screen", "capture and inspect"
    )) and not negated:
        res = GLOBAL_REGISTRY.execute_tool("screen_vision", {"source": "screen", "question": clean})
        if tool_cb:
            tool_cb("screen_vision", {"source": "screen"}, res)
        return (res.message, "screen_vision", res)

    if not negated and not question:
        # ── 6b-i. ABORT ACTIVE TASK / DICTATION / GUIDE ─────────────────────────
        if clean in ("stop task", "cancel task", "abort task", "abort", "stop everything"):
            from core.auto_driver import cancel_active_task
            from core.dictation import GLOBAL_DICTATION
            from core.engine import GLOBAL_ENGINE
            cancelled_task = cancel_active_task("voice_stop")
            typed_chars = GLOBAL_DICTATION.stop("voice_stop")
            GLOBAL_ENGINE.clear_guide()
            if cancelled_task or typed_chars:
                msg = f"Stopped everything active, {user_name}."
            else:
                msg = f"Nothing active to cancel right now, {user_name}."
            res = ToolExecutionResult(status="done", message=msg)
            return (msg, "kill_switch", res)

        # ── 6b-ii. LIVE VOICE DICTATION START ───────────────────────────────────
        if clean in (
            "start dictation", "dictation mode", "dictation mode on", "enable dictation",
            "start typing", "live typing", "live typing on", "voice typing",
            "jo bolu likh de", "likhna shuru kar", "likhna shuru karo", "typing shuru kar",
        ):
            from core.dictation import GLOBAL_DICTATION
            started = GLOBAL_DICTATION.start()
            msg = (
                f"Live typing is on, {user_name}. Focus any text box and speak — say 'stop dictation' or tap Escape twice to finish."
                if started
                else f"Live dictation is already running, {user_name}."
            )
            res = ToolExecutionResult(status="done", message=msg, data={"active": True})
            if tool_cb:
                tool_cb("dictation", {"action": "start"}, res)
            return (msg, "dictation", res)

        # ── 6b-iii. VISUAL GUIDE OVERLAY (NO CLICK) ─────────────────────────────
        if clean in ("clear guide", "hide guide", "remove highlight", "hide highlight", "guide hatao"):
            from core.engine import GLOBAL_ENGINE
            GLOBAL_ENGINE.clear_guide()
            msg = f"Cleared the visual guide, {user_name}."
            res = ToolExecutionResult(status="done", message=msg)
            return (msg, "screen_interact", res)

        guide_match = (
            re.match(r"^(?:show\s+me\s+where\s+(?:to\s+click\s+(?:for|on)?|is)|guide\s+me\s+to|highlight(?:\s+the)?)\s+(.+)$", clean)
            or re.match(r"^show\s+me\s+where\s+(?:the\s+)?(.+?)\s+is$", clean)
            or re.match(r"^(?:kaha\s+click\s+karu|dikha\s+kaha\s+hai)\s+(.+)$", clean)
            or re.match(r"^dikha\s+(.+?)\s+kaha\s+hai$", clean)
        )
        if guide_match:
            g_target = guide_match.group(1).strip()
            if g_target and len(g_target) >= 2:
                res = GLOBAL_REGISTRY.execute_tool("screen_interact", {"action": "guide", "target": g_target})
                if tool_cb:
                    tool_cb("screen_interact", {"action": "guide", "target": g_target}, res)
                return (res.message, "screen_interact", res)

        if clean in ("scroll down", "scroll up", "page down", "page up"):
            amt = 500 if "up" in clean else -500
            res = GLOBAL_REGISTRY.execute_tool("screen_interact", {"action": "scroll", "amount": amt})
            if tool_cb:
                tool_cb("screen_interact", {"action": "scroll", "amount": amt}, res)
            return (res.message, "screen_interact", res)

        click_match = re.match(r"^(double\s+click|right\s+click|click)(?:\s+on)?\s+(.+)$", clean)
        if click_match:
            act_raw = click_match.group(1).replace(" ", "_")
            target = click_match.group(2).strip()
            res = GLOBAL_REGISTRY.execute_tool("screen_interact", {"action": act_raw, "target": target})
            if tool_cb:
                tool_cb("screen_interact", {"action": act_raw, "target": target}, res)
            return (res.message, "screen_interact", res)

        # ── 6d. INSTANT SCREEN DOUBT & SNIP-REGION EXPLAINER ────────────────────
        snip_triggers = (
            "snip and explain", "snip & explain", "snip explain", "snip screen", "snip this",
            "snip mode", "snip samjha", "snip samjhao", "snip karke", "snip karo", "snip kar",
            "take a snip", "crop karke", "crop screen", "crop and explain",
            "select screen", "select a part", "select part", "select region", "pick region",
            "explain selection", "explain selected part", "explain this part",
            "yeh part samjha", "ye part samjha", "screen ka part samjha", "ye hissa samjha",
            "yeh hissa samjha", "select karke", "area select", "region explain",
        )
        if clean in ("snip", "instant snip", "crop") or any(p in clean for p in snip_triggers):
            from core.engine import GLOBAL_ENGINE
            if GLOBAL_ENGINE.request_snip(clean):
                msg = "Drag over the part you want me to explain — press Escape or right-click to cancel."
                res = ToolExecutionResult(status="done", message=msg, data={"action": "snip_opened"})
                if tool_cb:
                    tool_cb("study_explain", {"mode": "snip"}, res)
                return (msg, "study_explain", res)
            res = GLOBAL_REGISTRY.execute_tool("study_explain", {"question": clean})
            if tool_cb:
                tool_cb("study_explain", {"mode": "screen_fallback"}, res)
            return (res.message, "study_explain", res)

        explain_exact = (
            "explain this", "explain that", "yeh samjha", "ye samjha", "yeh samjhao", "ye samjhao",
            "ise samjha", "isko samjha", "solve this", "yeh solve karo", "ye solve karo", "math solve karo",
        )
        explain_substr = (
            "explain my screen", "explain screen", "explain this screen", "explain the screen",
            "explain what is on my screen", "explain whats on my screen",
            "screen samjha", "screen samjhao", "doubt samjha", "doubt samjhao",
            "is doubt ko samjha", "solve on screen", "solve my screen", "solve the screen",
            "study explain", "screen doubt", "explain doubt",
        )
        has_inline_eq = bool(re.search(r"[=+\-*/^]", clean))
        if (not has_inline_eq) and (clean in explain_exact or any(p in clean for p in explain_substr)):
            res = GLOBAL_REGISTRY.execute_tool("study_explain", {"question": clean})
            if tool_cb:
                tool_cb("study_explain", {"mode": "screen"}, res)
            return (res.message, "study_explain", res)

    # ── 7. HARDWARE TELEMETRY ───────────────────────────────────────────────────
    if any(p in clean for p in ("system status", "telemetry", "hardware status", "how much ram", "cpu load", "check battery", "diagnostics", "hardware diagnostic")) and not negated:
        res = GLOBAL_REGISTRY.execute_tool("system_telemetry", {})
        if tool_cb:
            tool_cb("system_telemetry", {}, res)
        return (res.message, "system_telemetry", res)

    # ── 8. FILE MANAGEMENT (Locate, Open, Reveal, Read) ─────────────────────────
    if not negated:
        locate_match = re.match(
            r"^(?:locate|find|search\s+for|where\s+is)\s+(?:the\s+|my\s+)?(file|document|pdf|folder)?\s*(.+)$",
            clean,
        )
        if locate_match:
            explicit_kind = bool(locate_match.group(1))
            target_name = locate_match.group(2).strip()
            has_ext = bool(_FILE_EXT_RE.search(target_name))
            # Avoid false positives like "where is Paris" or web search queries
            if (explicit_kind or has_ext) and not any(w in target_name for w in ("on the web", "online", "google", "youtube", "weather", "news")):
                res = GLOBAL_REGISTRY.execute_tool("file_commander", {"action": "locate", "query": target_name})
                if tool_cb:
                    tool_cb("file_commander", {"action": "locate", "query": target_name}, res)
                return (res.message, "file_commander", res)

        if not question:
            open_file_match = re.match(r"^(?:open\s+file|open\s+document|open\s+pdf)\s+(.+)$", clean)
            if open_file_match:
                target_name = open_file_match.group(1).strip()
                res = GLOBAL_REGISTRY.execute_tool("file_commander", {"action": "open", "query": target_name})
                if tool_cb:
                    tool_cb("file_commander", {"action": "open", "query": target_name}, res)
                return (res.message, "file_commander", res)

            reveal_match = re.match(r"^(?:reveal\s+file|show\s+file\s+in\s+explorer|show\s+in\s+explorer)\s+(.+)$", clean)
            if reveal_match:
                target_name = reveal_match.group(1).strip()
                res = GLOBAL_REGISTRY.execute_tool("file_commander", {"action": "reveal", "query": target_name})
                if tool_cb:
                    tool_cb("file_commander", {"action": "reveal", "query": target_name}, res)
                return (res.message, "file_commander", res)

            read_file_match = re.match(r"^(?:read\s+file|read\s+document)\s+(.+)$", clean)
            if read_file_match:
                target_name = read_file_match.group(1).strip()
                res = GLOBAL_REGISTRY.execute_tool("file_commander", {"action": "read", "query": target_name})
                if tool_cb:
                    tool_cb("file_commander", {"action": "read", "query": target_name}, res)
                return (res.message, "file_commander", res)

            # ── 9. APPLICATIONS (Launch & Close via app_launcher) ───────────────
            open_app_match = re.match(r"^(?:open|launch|start|run)(?:\s+up)?(?:\s+(?:the|an|app))?\s+([a-zA-Z0-9_\-\s\.]+)$", clean)
            if open_app_match:
                app_name = open_app_match.group(1).strip()
                prose_tokens = re.search(
                    r"\b(?:and|then|after|file|folder|manager|search|scroll|wallpaper|screenshot|draw|canvas|dictation|typing|type|write|play|volume|brightness)\b",
                    app_name,
                )
                if (
                    len(app_name.split()) <= 3
                    and "," not in app_name
                    and not prose_tokens
                    and app_name not in (
                        "file", "document", "pdf", "camera", "screen", "desktop",
                        "gesture", "gestures", "hand gesture", "hand gestures",
                        "canvas", "canvas mode", "hand gesture canvas",
                        "dictation", "dictation mode", "live typing", "voice typing",
                        "screenshot", "weather", "song", "music", "video",
                        "diagnostics", "diagnostic", "morning briefing", "briefing",
                    )
                ):
                    res = GLOBAL_REGISTRY.execute_tool("app_launcher", {"action": "open", "app_name": app_name})
                    if tool_cb:
                        tool_cb("app_launcher", {"action": "open", "app_name": app_name}, res)
                    return (res.message, "app_launcher", res)

            close_app_match = re.match(r"^(?:close|quit|kill|terminate|exit)\s+(?:the\s+)?([a-zA-Z0-9_\-\s\.]+)$", clean)
            if close_app_match:
                app_name = close_app_match.group(1).strip()
                if (
                    len(app_name.split()) <= 3
                    and not re.search(r"\b(?:and|then|all|tab|window)\b", app_name)
                    and app_name not in ("gesture", "gestures", "hand gesture", "canvas", "dictation")
                ):
                    res = GLOBAL_REGISTRY.execute_tool("app_launcher", {"action": "close", "app_name": app_name})
                    if tool_cb:
                        tool_cb("app_launcher", {"action": "close", "app_name": app_name}, res)
                    return (res.message, "app_launcher", res)

            if re.match(r"^(?:list\s+running\s+apps|running\s+tasks|running\s+processes|show\s+running\s+apps)$", clean):
                res = GLOBAL_REGISTRY.execute_tool("app_launcher", {"action": "list_running", "app_name": ""})
                if tool_cb:
                    tool_cb("app_launcher", {"action": "list_running"}, res)
                return (res.message, "app_launcher", res)

    # ── 10. AI HAND GESTURE WORKSTATION ─────────────────────────────────────────
    if not negated and not question:
        if any(p in clean for p in (
            "activate hand gesture", "start hand gesture", "turn on hand gesture",
            "enable hand gesture", "launch hand gesture", "hand gesture mode",
            "activate hand gestures", "start hand gestures", "enable hand gestures",
            "activate gesture", "activate gestures", "turn on gestures"
        )):
            res = GLOBAL_REGISTRY.execute_tool("hand_gesture", {"action": "activate"})
            if tool_cb:
                tool_cb("hand_gesture", {"action": "activate"}, res)
            return (res.message, "hand_gesture", res)

    if not negated and not question:
        # ── 10b. HAND-GESTURE CANVAS MODE & VOICE DRAWING ───────────────────────
        if clean in (
            "open canvas", "canvas mode", "start canvas", "hand gesture canvas",
            "open hand gesture canvas", "canvas chalu kar", "canvas kholo",
        ):
            res = GLOBAL_REGISTRY.execute_tool("hand_gesture", {"action": "canvas"})
            if tool_cb:
                tool_cb("hand_gesture", {"action": "canvas"}, res)
            return (res.message, "hand_gesture", res)

        if clean in ("clear canvas", "erase canvas", "canvas saaf kar", "canvas clear kar"):
            res = GLOBAL_REGISTRY.execute_tool("hand_gesture", {"action": "clear"})
            if tool_cb:
                tool_cb("hand_gesture", {"action": "clear"}, res)
            return (res.message, "hand_gesture", res)

        if clean in ("save canvas", "save drawing", "save artwork"):
            res = GLOBAL_REGISTRY.execute_tool("hand_gesture", {"action": "save"})
            if tool_cb:
                tool_cb("hand_gesture", {"action": "save"}, res)
            return (res.message, "hand_gesture", res)

        draw_match = (
            re.match(r"^(?:open\s+canvas\s+and\s+)?(?:draw|sketch)\s+(.+?)\s+(?:on|in)\s+(?:the\s+)?(?:hand\s+gesture\s+)?(?:air\s+)?canvas$", clean)
            or re.match(r"^(?:in|on)\s+(?:the\s+)?(?:hand\s+gesture\s+)?canvas\s+(?:draw|sketch)\s+(.+)$", clean)
            or re.match(r"^hand\s+gesture\s+(?:mein|me)\s+(?:canvas\s+(?:chalu|open)\s+karke\s+)?(.+?)\s+draw\s+kar(?:o|de)?$", clean)
            or re.match(r"^canvas\s+(?:mein|me)\s+(.+?)\s+draw\s+kar(?:o|de)?$", clean)
        )
        if not draw_match:
            # Also handle bare instant math shapes (e.g. "draw benzene ring", "draw a golden star")
            # in 0 ms without waiting for a cloud LLM round-trip.
            bare_draw = re.match(r"^(?:draw|sketch)\s+(?:a|an|the|ek\s+)?([a-z0-9\s#]+)$", clean)
            if bare_draw:
                cand = bare_draw.group(1).strip()
                if re.search(
                    r"\b(?:benzene|circle|square|rectangle|triangle|diamond|rhombus|pentagon|hexagon|"
                    r"star|heart|arrow|infinity|spiral|house|smiley|smile|happy face|axes|graph|grid|sun)\b",
                    cand,
                ):
                    draw_match = bare_draw
        if draw_match:
            draw_prompt = draw_match.group(1).strip()
            draw_prompt = re.sub(r"^(?:a|an|the|ek)\s+", "", draw_prompt).strip()
            if draw_prompt and len(draw_prompt) >= 2:
                res = GLOBAL_REGISTRY.execute_tool("hand_gesture", {"action": "draw", "drawing": draw_prompt})
                if tool_cb:
                    tool_cb("hand_gesture", {"action": "draw", "drawing": draw_prompt}, res)
                return (res.message, "hand_gesture", res)

        if any(p in clean for p in (
            "stop hand gesture", "deactivate hand gesture", "turn off hand gesture",
            "disable hand gesture", "close hand gesture", "stop hand gestures",
            "deactivate hand gestures", "disable hand gestures", "stop gesture",
            "stop gestures", "deactivate gestures"
        )):
            res = GLOBAL_REGISTRY.execute_tool("hand_gesture", {"action": "deactivate"})
            if tool_cb:
                tool_cb("hand_gesture", {"action": "deactivate"}, res)
            return (res.message, "hand_gesture", res)

        if any(p in clean for p in ("toggle hand gesture", "switch hand gesture")):
            res = GLOBAL_REGISTRY.execute_tool("hand_gesture", {"action": "toggle"})
            if tool_cb:
                tool_cb("hand_gesture", {"action": "toggle"}, res)
            return (res.message, "hand_gesture", res)

    if any(p in clean for p in ("hand gesture status", "is hand gesture running", "is hand gesture active")):
        res = GLOBAL_REGISTRY.execute_tool("hand_gesture", {"action": "status"})
        if tool_cb:
            tool_cb("hand_gesture", {"action": "status"}, res)
        return (res.message, "hand_gesture", res)

    # ── 11. PERSISTENT NEURAL MEMORY ────────────────────────────────────────────
    if any(p in clean for p in ("what do you remember", "what are my memories", "list my memories", "show my memories", "what is in your memory", "recall my memories", "what do you know about me")):
        facts = GLOBAL_MEMORY.get_all_facts()
        if facts:
            fact_lines = [f"• {f['fact']}" for f in facts[-5:]]
            msg = f"Here's what I've got saved for you, {user_name}:\n" + "\n".join(fact_lines)
        else:
            msg = f"Nothing custom saved yet, {user_name}. Tell me anything you want me to remember!"
        res = ToolExecutionResult(status="done", message=msg)
        return (msg, "memory_manager", res)

    # Specific recall: "what is my favorite game", "what is my preferred editor"
    what_my_match = re.match(r"^what(?:'s|\s+is)\s+my\s+([a-zA-Z0-9_\s]+)$", clean)
    if what_my_match:
        item_query = what_my_match.group(1).strip()
        results = GLOBAL_MEMORY.recall(item_query)
        if results:
            msg = f"You told me earlier: {results[0]}."
            res = ToolExecutionResult(status="done", message=msg, data={"results": results})
            return (msg, "memory_manager", res)

    if not negated and not low.rstrip().endswith("?"):
        # Remember key-value: "remember my favorite game is GTA V", "remember my car is tesla"
        rem_kv_match = re.match(r"^remember\s+(?:that\s+)?my\s+([a-zA-Z0-9_\s]+?)\s+(?:is|to\s+be)\s+(.+)$", clean_raw, flags=re.IGNORECASE)
        if rem_kv_match:
            key = rem_kv_match.group(1).strip().lower()
            val = rem_kv_match.group(2).strip().rstrip(".")
            if key and val and not re.search(r"\b(?:what|where|who|why|when|how)\b", val, re.IGNORECASE):
                GLOBAL_MEMORY.remember(key, val)
                msg = f"Got it, {user_name}—I'll remember your {key} is {val}."
                res = ToolExecutionResult(status="done", message=msg, data={"key": key, "value": val})
                return (msg, "memory_manager", res)

        # Remember general fact: "remember that I need to call Alex tomorrow" (skip "remember me", questions)
        rem_fact_match = re.match(r"^remember\s+(?:that\s+)?(.+)$", clean_raw, flags=re.IGNORECASE)
        if rem_fact_match:
            fact = rem_fact_match.group(1).strip().rstrip(".")
            fact_low = fact.lower()
            trivial_targets = {"me", "us", "this", "that", "it", "you", "him", "her", "them"}
            if (
                fact
                and fact_low not in trivial_targets
                and len(fact.split()) >= 2
                and not re.search(r"\b(?:what|where|who|why|when|how)\b", fact_low)
            ):
                GLOBAL_MEMORY.add_fact(fact)
                msg = f"Locked into memory, {user_name}: '{fact}'."
                res = ToolExecutionResult(status="done", message=msg, data={"fact": fact})
                return (msg, "memory_manager", res)

    # ── 12. VOICE SYNTHESIS SETTINGS ────────────────────────────────────────────
    if not negated and not question:
        change_voice_match = re.match(r"^(?:change|switch|set)\s+(?:your\s+|the\s+)?voice\s+(?:to\s+)?([a-zA-Z0-9_\s]+)$", clean)
        if change_voice_match:
            v_target = change_voice_match.group(1).strip().lower().replace(" ", "_")
            from core.voice_engine import GLOBAL_VOICE
            if v_target in GLOBAL_VOICE.ALT_VOICES:
                resolved_voice = GLOBAL_VOICE.ALT_VOICES[v_target]
                GLOBAL_VOICE.set_voice(resolved_voice)
                msg = f"Switched over to {v_target.replace('_', ' ').title()}, {user_name}! Feel more like a friend now?"
                res = ToolExecutionResult(status="done", message=msg, data={"voice": resolved_voice, "alias": v_target})
                return (msg, "voice_control", res)
            if len(v_target) >= 3:
                for k, v in GLOBAL_VOICE.ALT_VOICES.items():
                    if v_target in k.split("_") or k.startswith(v_target):
                        GLOBAL_VOICE.set_voice(v)
                        msg = f"Switched over to {k.replace('_', ' ').title()}, {user_name}! Feel better?"
                        res = ToolExecutionResult(status="done", message=msg, data={"voice": v, "alias": k})
                        return (msg, "voice_control", res)

    if any(p in clean for p in ("list voices", "available voices", "show voices")):
        from core.voice_engine import GLOBAL_VOICE
        v_list = [f"• {label}" for label, _ in GLOBAL_VOICE.get_available_voices()]
        msg = f"Here are my voice picks, {user_name}:\n" + "\n".join(v_list) + "\nJust tell me 'switch voice to Andrew' or 'change voice to Brian' anytime."
        res = ToolExecutionResult(status="done", message=msg)
        return (msg, "voice_control", res)

    # ── 13. DESKTOP SHORTCUT CREATOR ────────────────────────────────────────────
    if not negated and not question and any(p in clean for p in ("create desktop shortcut", "add desktop shortcut", "make desktop shortcut", "create shortcut", "pin to desktop")):
        from create_shortcut import create_desktop_shortcut
        ok, msg = create_desktop_shortcut()
        if ok:
            reply = f"Done deal, {user_name} — dropped your JARVIS shortcut right on your Desktop."
        else:
            reply = f"Hit a bump making that shortcut, {user_name}: {msg}"
        res = ToolExecutionResult(status="done" if ok else "failed", message=reply)
        return (reply, "desktop_shortcut", res)

    # ── 14. WINDOWS POPUP NOTIFICATIONS & SMART REPLY ENGINE ──────────────────
    try:
        from actions.notifications import has_pending_reply
        if has_pending_reply():
            if clean in (
                "yes send", "yes send it", "send it", "send reply", "send the reply",
                "confirm send", "haan bhej do", "bhej do",
            ):
                res = GLOBAL_REGISTRY.execute_tool("notifications", {"action": "send_reply"})
                if tool_cb:
                    tool_cb("notifications", {"action": "send_reply"}, res)
                return (res.message, "notifications", res)
            if clean in ("cancel reply", "dont send", "don't send", "mat bhejo", "cancel send"):
                res = GLOBAL_REGISTRY.execute_tool("notifications", {"action": "cancel_reply"})
                if tool_cb:
                    tool_cb("notifications", {"action": "cancel_reply"}, res)
                return (res.message, "notifications", res)
            re_edit = re.match(r"^(?:change\s+(?:it|reply)\s+to|edit\s+reply\s+to|instead\s+(?:write|say))\s+(.+)$", clean_raw, flags=re.IGNORECASE)
            if re_edit:
                res = GLOBAL_REGISTRY.execute_tool("notifications", {"action": "draft_reply", "reply_instruction": re_edit.group(1).strip()})
                if tool_cb:
                    tool_cb("notifications", {"action": "draft_reply"}, res)
                return (res.message, "notifications", res)
    except Exception as exc:
        print(f"[LocalCommander] Pending reply check notice: {exc}")

    want_otp = any(w in clean for w in ("with otp", "include otp", "read otp", "tell otp", "otp batao"))

    if not negated and any(p in clean for p in ("mark notifications read", "clear notifications", "clear my notifications", "notifications clear")):
        res = GLOBAL_REGISTRY.execute_tool("notifications", {"action": "mark_read"})
        if tool_cb:
            tool_cb("notifications", {"action": "mark_read"}, res)
        return (res.message, "notifications", res)

    # Specific person/app popup query: "what did rahul send", "rahul ne kya bheja", "whatsapp notifications"
    notif_from = (
        re.search(r"what\s+did\s+([a-zA-Z0-9_.\s]+?)\s+(?:send|message|text|write|mail)", clean)
        or re.search(r"([a-zA-Z0-9_.\s]+?)\s+(?:ne|pe)\s+kya\s+(?:bheja|likha|message\s+kiya|aaya)", clean)
        or re.search(r"(?:notifications|messages|dms|mails)\s+from\s+([a-zA-Z0-9_.\s]+)", clean)
        or re.search(r"^(?:check|read|show|get|tell)?\s*(?:my\s+|all\s+)?(whatsapp|instagram|insta|telegram|discord|gmail|email|outlook|phone\s*link)\s+(?:ke\s+)?(?:notifications|notification|messages|message|alerts|mails|mail|updates)$", clean)
    )
    if notif_from:
        target_q = notif_from.group(1).strip()
        if target_q == "insta":
            target_q = "instagram"
        elif target_q == "gmail":
            target_q = "email"
        res = GLOBAL_REGISTRY.execute_tool("notifications", {"action": "read_from", "query": target_q, "include_otp": want_otp})
        if tool_cb:
            tool_cb("notifications", {"action": "read_from", "query": target_q}, res)
        return (res.message, "notifications", res)

    if any(p in clean for p in (
        "read notifications", "read my notifications", "read all notifications", "notifications padho", "notification padho",
        "notifications read", "saare notifications padho", "who messaged me", "kisne kya bheja", "kiska message aaya",
        "read my messages"
    )):
        res = GLOBAL_REGISTRY.execute_tool("notifications", {"action": "read", "include_otp": want_otp})
        if tool_cb:
            tool_cb("notifications", {"action": "read"}, res)
        return (res.message, "notifications", res)

    if any(p in clean for p in (
        "check notifications", "check my notifications", "check all notifications", "any notifications",
        "notification summary", "unread notifications", "kya notifications", "kya notification",
        "mere notifications", "notifications check karo", "refresh notifications"
    )):
        res = GLOBAL_REGISTRY.execute_tool("notifications", {"action": "summary", "include_otp": want_otp})
        if tool_cb:
            tool_cb("notifications", {"action": "summary"}, res)
        return (res.message, "notifications", res)

    # Smart Reply draft: "reply to Rahul (on WhatsApp) saying I am in a meeting", "Rahul ko reply karo ..."
    reply_match = (
        re.match(r"^(?:smart\s+|intelligent\s+)?reply\s+(?:to\s+)?([a-zA-Z0-9_.@\s]+?)(?:\s+on\s+(whatsapp|instagram|insta|telegram|discord|email|gmail|outlook))?(?:\s+(?:saying|that|with)\s+(.+))?$", clean_raw, flags=re.IGNORECASE)
        or re.match(r"^([a-zA-Z0-9_.@\s]+?)\s+ko\s+(?:smart\s+)?reply\s+(?:karo|do|de\s+do|bhejo)(?:\s+(?:ki\s+)?(.+))?$", clean_raw, flags=re.IGNORECASE)
    )
    if reply_match and not negated:
        rec = (reply_match.group(1) or "").strip()
        if reply_match.re.groups >= 3:
            app_h = (reply_match.group(2) or "").strip().lower()
            inst = (reply_match.group(3) or "").strip()
        else:
            app_h = ""
            inst = (reply_match.group(2) or "").strip()
        if app_h == "insta":
            app_h = "instagram"
        if rec.lower() in ("last message", "latest notification", "this message", "notification"):
            rec = ""
        else:
            rec = _display_name_case(rec)
        res = GLOBAL_REGISTRY.execute_tool(
            "notifications",
            {"action": "draft_reply", "recipient": rec, "app_name": app_h, "reply_instruction": inst},
        )
        if tool_cb:
            tool_cb("notifications", {"action": "draft_reply", "recipient": rec, "app_name": app_h}, res)
        return (res.message, "notifications", res)

    # Not a local offline task -> delegate to LLM / cognitive matrix
    return None
