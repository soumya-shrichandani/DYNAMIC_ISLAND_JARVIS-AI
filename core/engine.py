"""
JARVIS - Central Orchestration Engine
Coordinates instant zero-lag offline local execution, voice synthesis, sensory audio streams, and cognitive LLM ladders.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# =========================================================================================
"""

from __future__ import annotations

import queue
import threading
import time
from typing import Callable, Dict, List

from config import get_first_name
from core.action_registry import GLOBAL_REGISTRY, ToolExecutionResult
from core.audio_manager import GLOBAL_AUDIO_MANAGER
from core.auto_driver import cancel_active_task
from core.dictation import GLOBAL_DICTATION
from core.focus_shield import GLOBAL_FOCUS
from core.kill_switch import GLOBAL_KILL_SWITCH
from core.llm_matrix import GLOBAL_LLM
from core.local_commander import has_llm_key, try_handle_local_command
from core.stt_engine import GLOBAL_STT
from core.voice_engine import GLOBAL_VOICE
from core.wake_word import GLOBAL_WAKE

_NOTIF_CFG_TTL_S = 30.0


class JarvisEngine:
    """The central nervous system of JARVIS."""

    def __init__(self):
        self._is_running = False
        self._started = False
        self._log_callbacks: List[Callable[[str, str], None]] = []
        self._status_callbacks: List[Callable[[str], None]] = []
        self._message_callbacks: List[Callable[[str, str], None]] = []
        self._tool_callbacks: List[Callable[[str, Dict, ToolExecutionResult], None]] = []
        self._alert_callbacks: List[Callable[[str, str, str, str], None]] = []
        self._snip_callbacks: List[Callable[[str], None]] = []
        self._guide_callbacks: List[Callable[[int, int, int, int, str, str, float], None]] = []
        self._guide_clear_callbacks: List[Callable[[], None]] = []
        self._image_callbacks: List[Callable[[str, bytes, list, int], None]] = []
        self._image_clear_callbacks: List[Callable[[], None]] = []
        self._focus_tick_callbacks: List[Callable[[bool, str, int, int], None]] = []
        self._last_activity_mono: float = time.monotonic()
        self._cmd_queue: queue.Queue = queue.Queue()
        self._dispatch_thread: threading.Thread | None = None
        self._notif_cfg_cache: Dict = {}
        self._notif_cfg_ts: float = 0.0
        self._hooks_registered = False
        self._routines_engine = None
        self._lock = threading.Lock()

    def add_log_callback(self, cb: Callable[[str, str], None]) -> None:
        with self._lock:
            self._log_callbacks.append(cb)

    def add_status_callback(self, cb: Callable[[str], None]) -> None:
        with self._lock:
            self._status_callbacks.append(cb)

    def add_message_callback(self, cb: Callable[[str, str], None]) -> None:
        with self._lock:
            self._message_callbacks.append(cb)

    def add_tool_callback(self, cb: Callable[[str, Dict, ToolExecutionResult], None]) -> None:
        with self._lock:
            self._tool_callbacks.append(cb)

    def add_alert_callback(self, cb: Callable[[str, str, str, str], None]) -> None:
        """Receives (category, title, message, severity) alerts for toasts & HUD."""
        with self._lock:
            self._alert_callbacks.append(cb)

    def add_snip_callback(self, cb: Callable[[str], None]) -> None:
        """Receives a question string when the user asks for an interactive screen snip."""
        with self._lock:
            self._snip_callbacks.append(cb)

    def add_guide_callback(self, cb: Callable[[int, int, int, int, str, str, float], None]) -> None:
        """Receives (left, top, width, height, label, step_text, duration_s) for Visual Guide Overlay."""
        with self._lock:
            self._guide_callbacks.append(cb)

    def add_guide_clear_callback(self, cb: Callable[[], None]) -> None:
        """Receives clear signal to hide any active Visual Guide highlight."""
        with self._lock:
            self._guide_clear_callbacks.append(cb)

    def request_guide(
        self,
        left: int,
        top: int,
        width: int,
        height: int,
        label: str = "",
        step_text: str = "",
        duration_s: float = 6.5,
    ) -> bool:
        """Draws a non-blocking click-through glowing box + arrow on screen without clicking."""
        with self._lock:
            cbs = list(self._guide_callbacks)
        if not cbs:
            return False
        for cb in cbs:
            try:
                cb(int(left), int(top), int(width), int(height), str(label), str(step_text), float(duration_s))
            except Exception as exc:
                print(f"[Engine] Guide callback error: {exc}")
        return True

    def clear_guide(self) -> None:
        """Hides any visible Visual Guide overlay."""
        with self._lock:
            cbs = list(self._guide_clear_callbacks)
        for cb in cbs:
            try:
                cb()
            except Exception as exc:
                print(f"[Engine] Guide clear callback error: {exc}")

    def add_image_callback(self, cb: Callable[[str, bytes, list, int], None]) -> None:
        """Receives (title, image_bytes, candidates, start_idx) for the in-memory ImagePopup."""
        with self._lock:
            self._image_callbacks.append(cb)

    def add_image_clear_callback(self, cb: Callable[[], None]) -> None:
        """Receives clear signal to hide any visible ImagePopup."""
        with self._lock:
            self._image_clear_callbacks.append(cb)

    def request_image(
        self,
        title: str,
        image_bytes: bytes,
        candidates: list,
        start_idx: int = 0,
    ) -> bool:
        """Displays streamed in-memory image bytes in the floating JARVIS ImagePopup card."""
        with self._lock:
            cbs = list(self._image_callbacks)
        if not cbs:
            return False
        for cb in cbs:
            try:
                cb(str(title), bytes(image_bytes), list(candidates), int(start_idx))
            except Exception as exc:
                print(f"[Engine] Image callback error: {exc}")
        return True

    def clear_image_popup(self) -> None:
        """Closes any visible floating ImagePopup card."""
        with self._lock:
            cbs = list(self._image_clear_callbacks)
        for cb in cbs:
            try:
                cb()
            except Exception as exc:
                print(f"[Engine] Image clear callback error: {exc}")

    def add_focus_tick_callback(self, cb: Callable[[bool, str, int, int], None]) -> None:
        """Receives (active, label, remaining_s, total_s) updates for Dynamic Island Focus Shield."""
        with self._lock:
            self._focus_tick_callbacks.append(cb)
        st = GLOBAL_FOCUS.status()
        try:
            cb(bool(st["active"]), str(st["label"]), int(st["remaining_seconds"]), int(st["total_seconds"]))
        except Exception:
            pass

    def _on_focus_tick(self, active: bool, label: str, remaining_s: int, total_s: int) -> None:
        with self._lock:
            cbs = list(self._focus_tick_callbacks)
        for cb in cbs:
            try:
                cb(active, label, remaining_s, total_s)
            except Exception as exc:
                print(f"[Engine] Focus tick callback error: {exc}")

    def _on_focus_event(self, kind: str, label: str, msg: str) -> None:
        if kind == "nudge":
            self.emit_alert("focus", f"Focus Shield • {label}", msg, "warning")
            if not GLOBAL_AUDIO_MANAGER.is_muted and not GLOBAL_VOICE.is_speaking:
                self.speak(msg)
        elif kind == "finished":
            self.emit_alert("focus", f"{label} Complete!", msg, "info")
            self._emit_message("assistant", msg)
            if not GLOBAL_AUDIO_MANAGER.is_muted:
                self.speak(msg)
        elif kind == "started":
            self.emit_alert("focus", f"Focus Shield • {label}", msg, "info")

    def _emit_message(self, role: str, text: str) -> None:
        with self._lock:
            cbs = list(self._message_callbacks)
        for cb in cbs:
            try:
                cb(role, text)
            except Exception as exc:
                print(f"[Engine] Message callback error: {exc}")

    def request_snip(self, question: str = "") -> bool:
        """Triggers the main-thread SnipOverlay picker. Returns True if a listener is attached."""
        with self._lock:
            cbs = list(self._snip_callbacks)
        if not cbs:
            return False
        for cb in cbs:
            try:
                cb(question)
            except Exception as exc:
                print(f"[Engine] Snip callback error: {exc}")
        return True

    def emit_alert(self, category: str, title: str, message: str, severity: str = "info") -> None:
        self.log(f"[{category.upper()}] {title}: {message}", "ALERT")
        with self._lock:
            cbs = list(self._alert_callbacks)
        for cb in cbs:
            try:
                cb(category, title, message, severity)
            except Exception as exc:
                print(f"[Engine] Alert callback error: {exc}")

    def log(self, message: str, level: str = "INFO") -> None:
        timestamp = time.strftime("%H:%M:%S")
        formatted = f"[{timestamp}] [{level}] {message}"
        print(formatted)
        with self._lock:
            cbs = list(self._log_callbacks)
        for cb in cbs:
            try:
                cb(level, formatted)
            except Exception as exc:
                print(f"[Engine] Log callback error: {exc}")

    def set_status(self, status: str) -> None:
        with self._lock:
            cbs = list(self._status_callbacks)
        for cb in cbs:
            try:
                cb(status)
            except Exception as exc:
                print(f"[Engine] Status callback error: {exc}")

    def _restore_idle_status(self) -> None:
        """Restores LISTENING/STANDBY without clobbering VOCALIZING or OFFLINE."""
        with self._lock:
            running = self._is_running
        if not running or GLOBAL_VOICE.is_speaking:
            return
        self.set_status("LISTENING" if GLOBAL_WAKE.is_awake else "STANDBY (SAY 'HEY JARVIS')")

    def _get_notifications_cfg(self) -> Dict:
        now = time.monotonic()
        with self._lock:
            if self._notif_cfg_ts > 0 and (now - self._notif_cfg_ts) < _NOTIF_CFG_TTL_S:
                return dict(self._notif_cfg_cache)
        try:
            from config import load_config
            cfg = dict(load_config().get("notifications", {}) or {})
        except Exception as exc:
            self.log(f"Notification config read error: {exc}", "WARN")
            with self._lock:
                return dict(self._notif_cfg_cache)
        with self._lock:
            self._notif_cfg_cache = cfg
            self._notif_cfg_ts = now
        return dict(cfg)

    # =========================================================================================
    # >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
    # =========================================================================================

    def start(self) -> None:
        """Initializes all hardware listeners, action discovery, and background loops (idempotent)."""
        with self._lock:
            if self._started:
                return
            self._started = True
            self._is_running = True
            register_hooks = not self._hooks_registered
            self._hooks_registered = True

        self.log("Initializing JARVIS core systems (By Soumya shrichandani)...")

        # 1. Discover all tools & plugins
        tool_count = GLOBAL_REGISTRY.discover_all()
        self.log(f"Autonomous Tool Registry: {tool_count} actions successfully loaded.", "SUCCESS")

        # 2. Hook speech recognition, wake word, voice speaking, dictation, and global Esc×2 kill switch
        if register_hooks:
            GLOBAL_STT.add_transcript_callback(self._on_user_speech)
            GLOBAL_WAKE.add_state_callback(self._on_wake_state)
            GLOBAL_VOICE.add_speaking_callback(self._on_voice_speaking_state)
            GLOBAL_DICTATION.add_state_callback(self._on_dictation_state)
            GLOBAL_FOCUS.add_tick_callback(self._on_focus_tick)
            GLOBAL_FOCUS.add_event_callback(self._on_focus_event)
            GLOBAL_KILL_SWITCH.register("dictation", lambda r: GLOBAL_DICTATION.stop(r))
            GLOBAL_KILL_SWITCH.register("auto_driver", lambda r: cancel_active_task(r))
            GLOBAL_KILL_SWITCH.register("guide", lambda _r: self.clear_guide())
            GLOBAL_KILL_SWITCH.register("image_popup", lambda _r: self.clear_image_popup())
            GLOBAL_KILL_SWITCH.register("voice", lambda _r: GLOBAL_VOICE.stop())
            GLOBAL_KILL_SWITCH.register(
                "status_toast",
                lambda _r: self.emit_alert("system", "Stopped (Esc×2)", "Active task, dictation, guide & speech cancelled.", "warning"),
            )
            GLOBAL_KILL_SWITCH.register_speech_kill("voice", lambda _r: GLOBAL_VOICE.stop())
            GLOBAL_KILL_SWITCH.register_speech_kill(
                "toast",
                lambda _r: self.emit_alert("system", "Silenced (Alt+Q)", "Voice output stopped.", "info"),
            )

        GLOBAL_KILL_SWITCH.start()

        # 3. Start single serialized command dispatch worker
        worker = threading.Thread(target=self._dispatch_loop, daemon=True, name="JarvisDispatch")
        with self._lock:
            self._dispatch_thread = worker
        worker.start()

        # 4. Start STT as the SINGLE microphone owner and pre-warm LLM client
        stt_ok = GLOBAL_STT.start()
        if not stt_ok:
            self.log("Voice microphone listener could not start; text terminal remains active.", "WARN")
        threading.Thread(target=GLOBAL_LLM.warm_up, daemon=True).start()
        threading.Thread(target=self._health_and_proactive_loop, daemon=True).start()
        threading.Thread(target=self._startup_notification_briefing, daemon=True).start()
        self._attach_routines()

        self.set_status("LISTENING" if GLOBAL_WAKE.is_awake else "STANDBY")
        self.log(f"JARVIS is fully operational and standing by, {get_first_name()}.", "READY")

    def stop(self) -> None:
        """Gracefully shuts down audio and background threads."""
        with self._lock:
            was_running = self._is_running
            self._is_running = False
            self._started = False
            routines_eng = self._routines_engine
            self._routines_engine = None
            dispatch_th = self._dispatch_thread
            self._dispatch_thread = None

        self._cmd_queue.put(None)
        if dispatch_th is not None and dispatch_th is not threading.current_thread():
            dispatch_th.join(timeout=1.5)
        if routines_eng is not None:
            try:
                routines_eng.shutdown()
            except Exception as exc:
                print(f"[Engine] Routines shutdown notice: {exc}")

        GLOBAL_DICTATION.stop("shutdown")
        GLOBAL_FOCUS.stop("shutdown")
        cancel_active_task("shutdown")
        self.clear_guide()
        self.clear_image_popup()
        GLOBAL_KILL_SWITCH.stop()
        GLOBAL_STT.stop()
        GLOBAL_AUDIO_MANAGER.stop_stream()
        GLOBAL_VOICE.stop()
        GLOBAL_WAKE.shutdown()
        if was_running:
            self.set_status("OFFLINE")
            self.log("JARVIS powered down.", "SYSTEM")

    def _on_wake_state(self, is_awake: bool) -> None:
        with self._lock:
            running = self._is_running
        if running and not GLOBAL_VOICE.is_speaking:
            self.set_status("LISTENING" if is_awake else "STANDBY (SAY 'HEY JARVIS')")

    def _on_voice_speaking_state(self, is_speaking: bool) -> None:
        """Pauses STT listening while speaking to prevent self-echo, with brief tail settle."""
        GLOBAL_STT.set_paused(is_speaking, settle_seconds=0.0 if is_speaking else 0.18)
        with self._lock:
            running = self._is_running
        if not running:
            return
        if is_speaking:
            self.set_status("VOCALIZING")
        else:
            self.set_status("LISTENING" if GLOBAL_WAKE.is_awake else "STANDBY (SAY 'HEY JARVIS')")

    def _on_dictation_state(self, active: bool) -> None:
        with self._lock:
            running = self._is_running
        if not running:
            return
        if active:
            self.set_status("DICTATION")
        else:
            self._restore_idle_status()

    def _on_user_speech(self, text: str) -> None:
        """Handles spoken input from microphone."""
        if GLOBAL_DICTATION.active:
            with self._lock:
                self._last_activity_mono = time.monotonic()
            msg = GLOBAL_DICTATION.handle_utterance(text)
            if msg:
                self.log(msg, "DICTATION")
                if msg.startswith("Dictation stopped"):
                    self.emit_alert("system", "Live Dictation Ended", msg, "info")
                elif msg.startswith("Paused typing:"):
                    self.emit_alert("system", "Dictation Paused", msg, "warning")
            return

        self.log(f"Acoustic input detected: '{text}'", "AUDIO")
        with self._lock:
            self._last_activity_mono = time.monotonic()

        should_process, command = GLOBAL_WAKE.process_utterance(text)
        if not should_process:
            self.log("Standby mode active: say 'Hey Jarvis' to wake.", "AUDIO")
            return

        if not command:
            self.speak(f"Yeah {get_first_name()}, I'm right here — what's up?")
            return

        self.process_command(command, source="voice")

    def process_command(self, user_text: str, source: str = "text") -> None:
        """
        Main command execution pipeline (serialized through a single worker queue).
        FIRST checks for instant local OS & hardware tasks.
        ONLY falls through to cloud cognitive models if user asks a general knowledge/creative query.
        """
        clean_input = (user_text or "").strip()
        if not clean_input:
            return

        self.log(f"Processing command [{source}]: {clean_input}", "CMD")
        if source != "routine":
            with self._lock:
                self._last_activity_mono = time.monotonic()
            GLOBAL_WAKE.wake("command")

        self._emit_message("user", clean_input)

        def tool_notify(tool_name: str, args: Dict, result: ToolExecutionResult):
            self.log(f"Executed: {tool_name} -> {result.status.upper()} ({result.message})", "TOOL")
            with self._lock:
                cbs = list(self._tool_callbacks)
            for cb in cbs:
                try:
                    cb(tool_name, args, result)
                except Exception as exc:
                    print(f"[Engine] Tool callback error: {exc}")

        with self._lock:
            running = self._is_running
        if running:
            self._cmd_queue.put((clean_input, source, tool_notify))
        else:
            # Allow direct invocation before start() (e.g. unit checks) without hanging.
            self._dispatch_worker(clean_input, source, tool_notify)

    def _dispatch_loop(self) -> None:
        while True:
            item = self._cmd_queue.get()
            try:
                if item is None:
                    return
                with self._lock:
                    running = self._is_running
                if not running:
                    continue
                user_text, source, tool_notify = item
                self._dispatch_worker(user_text, source, tool_notify)
            except Exception as exc:
                self.log(f"Dispatch loop error: {exc}", "ERROR")
            finally:
                self._cmd_queue.task_done()

    def _try_instant_safety_command(self, user_text: str, tool_notify: Callable) -> bool:
        """
        Handles ONLY zero-ambiguity instant safety/state commands before calling the AI Brain.
        Everything else goes straight to the AI Brain when online (falling back to hardcoded
        local commands automatically when offline or unreachable).
        """
        low = (user_text or "").strip().lower().rstrip(".!").strip()
        if low in ("stop speaking", "shut up", "be quiet", "quiet", "chup", "chup ho ja", "bolna band kar", "silence"):
            GLOBAL_VOICE.stop()
            self._restore_idle_status()
            return True
        if low in ("stop task", "cancel task", "abort task", "abort", "stop everything"):
            cancelled_task = cancel_active_task("voice_stop")
            typed_chars = GLOBAL_DICTATION.stop("voice_stop")
            self.clear_guide()
            msg = (
                f"Stopped everything active, {get_first_name()}."
                if (cancelled_task or typed_chars)
                else f"Nothing active to cancel right now, {get_first_name()}."
            )
            self._emit_message("assistant", msg)
            self.speak(msg)
            self._restore_idle_status()
            return True
        if low in ("clear guide", "hide guide", "remove highlight", "hide highlight", "guide hatao"):
            self.clear_guide()
            msg = f"Cleared the visual guide, {get_first_name()}."
            self._emit_message("assistant", msg)
            self.speak(msg)
            self._restore_idle_status()
            return True
        if low in ("stop dictation", "dictation off", "exit dictation", "dictation band karo", "stop typing"):
            total = GLOBAL_DICTATION.stop("voice_stop")
            msg = f"Live dictation stopped — typed {total} characters."
            self._emit_message("assistant", msg)
            self.speak(msg)
            self._restore_idle_status()
            return True
        return False

    def _run_offline_local_fallback(self, user_text: str, tool_notify: Callable) -> bool:
        local_acted = False

        def tracked_notify(tool_name: str, args: Dict, result: ToolExecutionResult):
            nonlocal local_acted
            local_acted = True
            tool_notify(tool_name, args, result)

        try:
            local_result = try_handle_local_command(user_text, tracked_notify)
            if local_result is not None:
                reply, _tool_name, _result = local_result
                GLOBAL_LLM.record_turn(user_text, reply)
                self._emit_message("assistant", reply)
                self.speak(reply)
                self._restore_idle_status()
                return True
        except Exception as exc:
            self.log(f"Offline local fallback error: {exc}", "ERROR")
            if local_acted:
                msg = f"Ah {get_first_name()}, I started that offline task but hit a snag finishing it."
                self._emit_message("assistant", msg)
                self.speak(msg)
                self._restore_idle_status()
                return True
        return False

    def _dispatch_worker(self, user_text: str, source: str, tool_notify: Callable) -> None:
        # ── STEP 0: INSTANT SAFETY CONTROLS ONLY (abort / clear guide / stop dictation) ──
        if self._try_instant_safety_command(user_text, tool_notify):
            return

        # ── STEP 1: AI BRAIN FIRST WHEN ONLINE (handles single & multi-step tasks) ──
        if has_llm_key():
            with self._lock:
                running = self._is_running
            if running:
                self.set_status("THINKING")
            ok, reply = self._execute_cognitive_worker(user_text, source, tool_notify)
            if ok:
                return
            # Model/network unreachable (offline) and ZERO tools executed -> fall back to hardcoded local tasks.
            self.log("AI brain unreachable — trying offline basic command fallback.", "WARN")
            if self._run_offline_local_fallback(user_text, tool_notify):
                return
            if reply:
                self._emit_message("assistant", reply)
                self.speak(reply)
            self._restore_idle_status()
            return

        # ── STEP 2: OFFLINE MODE (no API key configured) -> hardcoded basic tasks ──
        if self._run_offline_local_fallback(user_text, tool_notify):
            return
        msg = f"I'm offline without an AI key configured, {get_first_name()}, so I can only run basic local commands right now."
        self._emit_message("assistant", msg)
        self.speak(msg)
        self._restore_idle_status()

    def _execute_cognitive_worker(self, user_text: str, source: str, tool_notify: Callable) -> tuple[bool, str]:
        try:
            reply, ok = GLOBAL_LLM.generate_response_with_status(
                user_message=user_text,
                stream_callback=None,
                tool_callback=tool_notify,
            )
            if ok:
                self._emit_message("assistant", reply)
                self.speak(reply)
                return (True, reply)
            return (False, reply)
        except Exception as exc:
            err = f"Cognitive processing error: {exc}"
            self.log(err, "ERROR")
            return (False, f"Ah {get_first_name()}, hit a quick snag reaching the AI brain.")
        finally:
            self._restore_idle_status()

    def speak(self, text: str, priority: bool = False) -> None:
        GLOBAL_VOICE.speak(text, priority=priority)

    def _startup_notification_briefing(self) -> None:
        """Reads all unread app/email notifications shortly after startup and delivers an executive summary."""
        time.sleep(1.2)
        with self._lock:
            if not self._is_running:
                return
        try:
            from actions.notifications import build_startup_briefing

            n_cfg = self._get_notifications_cfg()
            if not n_cfg.get("enabled", True):
                return

            self.log("Checking Windows popup notifications...", "INFO")
            briefing = build_startup_briefing()
            if not briefing:
                return

            spoken, toast_title, toast_body, _count = briefing
            self.emit_alert("proactive", toast_title, toast_body, "info")
            self._emit_message("assistant", spoken)

            if n_cfg.get("announce_on_startup", True) and not GLOBAL_AUDIO_MANAGER.is_muted:
                self.speak(spoken)
        except Exception as exc:
            self.log(f"Startup notification check notice: {exc}", "WARN")

    def _health_and_proactive_loop(self) -> None:
        """Background monitor polling SystemMonitor thresholds and newly arrived app notifications."""
        try:
            from actions.system_monitor import SystemMonitor
            monitor = SystemMonitor()
        except Exception as exc:
            self.log(f"SystemMonitor unavailable: {exc}", "WARN")
            return

        # Warm up baseline psutil cpu_percent sample
        try:
            monitor.check_structured()
        except Exception as exc:
            self.log(f"SystemMonitor warm-up notice: {exc}", "INFO")

        while True:
            time.sleep(6.0)
            with self._lock:
                if not self._is_running:
                    break
            try:
                alerts = monitor.check_structured()
                for item in alerts:
                    self.emit_alert(
                        "health",
                        item.get("title", "System Alert"),
                        item.get("message", ""),
                        item.get("severity", "warning")
                    )
                    if item.get("severity") == "critical" and not GLOBAL_AUDIO_MANAGER.is_muted:
                        self.speak(f"{get_first_name()}, {item.get('message', '')}")
            except Exception as exc:
                self.log(f"Health monitor check error: {exc}", "WARN")

            # Live Windows notification watcher (lightweight read-only DB diff)
            try:
                from actions.notifications import poll_new_incoming_notifications

                n_cfg = self._get_notifications_cfg()
                if n_cfg.get("enabled", True):
                    fresh_notifs = poll_new_incoming_notifications()
                    if GLOBAL_FOCUS.active:
                        for _item in fresh_notifs[:3]:
                            GLOBAL_FOCUS.note_suppressed_alert()
                    else:
                        for item in fresh_notifs[:3]:
                            app_label = item.get("app_name", "App")
                            sender = item.get("sender", "")
                            body = (item.get("body") or "").strip()
                            title = f"{app_label} • {sender}" if sender and sender.lower() != app_label.lower() else app_label
                            if n_cfg.get("live_toast_alerts", True):
                                self.emit_alert("proactive", title, body[:150], "info")
                            if (
                                n_cfg.get("live_voice_alerts", False)
                                and GLOBAL_WAKE.is_awake
                                and not GLOBAL_AUDIO_MANAGER.is_muted
                                and not GLOBAL_VOICE.is_speaking
                            ):
                                speak_line = (
                                    f"New {app_label} notification from {sender}."
                                    if sender and sender.lower() != app_label.lower()
                                    else f"New {app_label} notification."
                                )
                                self.speak(speak_line)
            except Exception as exc:
                self.log(f"Notification watcher notice: {exc}", "WARN")

    def _attach_routines(self) -> None:
        """Wires core/routines and actions/proactive to emit reminder/check-in toasts & speech."""
        try:
            from core.routines import desktop as routines_desktop
            from actions.proactive import ProactiveEngine

            proactive = ProactiveEngine()

            def _ready() -> bool:
                with self._lock:
                    running = self._is_running
                return running and GLOBAL_WAKE.is_awake and not GLOBAL_VOICE.is_speaking and not GLOBAL_FOCUS.active

            def _idle() -> float:
                with self._lock:
                    last = self._last_activity_mono
                return max(0.0, time.monotonic() - last)

            def _say(text: str) -> None:
                clean = (text or "").strip()
                if not clean:
                    return
                self.emit_alert("reminder", "Reminder", clean, "warning")
                self._emit_message("assistant", f"Reminder: {clean}")
                if not GLOBAL_AUDIO_MANAGER.is_muted:
                    self.speak(f"Hey {get_first_name()}, reminder: {clean}")

            def _prompt(text: str) -> None:
                if text and text.strip():
                    self.process_command(text.strip(), source="routine")

            def _builtin(name: str, opts: dict) -> None:
                if name == "checkin":
                    if not _ready():
                        return
                    try:
                        from memory.memory_manager import load_memory
                        mem = load_memory()
                        focuses = (opts or {}).get("focuses") or []
                        recent_turns = [
                            f"{m['role']}: {m['content']}"
                            for m in GLOBAL_LLM.recent_history(6)
                        ]
                        prompt = proactive.build_prompt(
                            memory=mem,
                            monitors=None,
                            recent_turns=recent_turns,
                            focuses=focuses,
                        )
                        proactive.mark_triggered()
                        instruction = (
                            f"You are Jarvis, {get_first_name()}'s warm casual friend. "
                            "Write a single short spoken check-in sentence in plain English with no markdown."
                        )
                        reply = GLOBAL_LLM.generate_plain_text(instruction, prompt, max_tokens=120)
                        if reply and len(reply.strip()) > 3:
                            self.emit_alert("proactive", "Jarvis Check-In", reply.strip(), "info")
                            if not GLOBAL_AUDIO_MANAGER.is_muted:
                                self.speak(reply.strip())
                    except Exception as exc:
                        self.log(f"Proactive check-in notice: {exc}", "INFO")
                elif name == "briefing":
                    try:
                        from memory.config_manager import get_brief_enabled
                        if not get_brief_enabled():
                            return
                    except Exception:
                        pass
                    self.process_command("morning briefing", source="routine")
                elif name == "news_watch":
                    # Legacy routine from older builds; no longer seeded or polled here.
                    return

            host = routines_desktop.CallbackHost(
                ready=_ready,
                idle_seconds=_idle,
                say=_say,
                prompt=_prompt,
                builtin=_builtin,
                log=lambda m: self.log(m, "ROUTINE"),
            )
            eng = routines_desktop.attach(host, log=lambda m: self.log(m, "ROUTINE"))
            with self._lock:
                self._routines_engine = eng
            if eng is not None:
                eng.session_started(GLOBAL_WAKE.is_awake)
        except Exception as exc:
            self.log(f"Routines attachment notice: {exc}", "WARN")


# Global Singleton instance
GLOBAL_ENGINE = JarvisEngine()
