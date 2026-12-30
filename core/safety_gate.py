"""
JARVIS - Critical Action Safety Gate
Thread-safe, request-ID keyed authorization engine (honors config.system.require_confirmations).

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional


@dataclass
class _PendingAuth:
    request_id: str
    title: str
    details: str
    event: threading.Event = field(default_factory=threading.Event)
    result: bool = False


class SafetyGate:
    """Thread-safe authorization gate preventing double-approval races."""

    CRITICAL_KEYWORDS = {
        "shutdown", "restart", "reboot", "format", "delete_all",
        "wipe_memory", "factory_reset"
    }

    def __init__(self):
        self._lock = threading.Lock()
        self._pending: Dict[str, _PendingAuth] = {}
        self._queue: List[str] = []
        self._gui_callback: Optional[Callable[[str, str, str], None]] = None
        self._gui_hide_callback: Optional[Callable[[str], None]] = None

    def register_gui_callbacks(
        self,
        show_cb: Callable,
        hide_cb: Callable,
    ) -> None:
        """Connects GUI modal banner callbacks (supports 2-arg or 3-arg show_cb)."""
        with self._lock:
            self._gui_callback = show_cb
            self._gui_hide_callback = hide_cb

    def is_confirmation_enabled(self) -> bool:
        try:
            from config import get_value
            return bool(get_value("system", "require_confirmations", False))
        except Exception:
            return False

    def is_action_critical(self, action_name: str, params: Dict) -> bool:
        """Determines if an action poses irreversible system changes."""
        act = (action_name or "").lower()
        if any(kw in act for kw in self.CRITICAL_KEYWORDS):
            return True
        if act in ("file_commander", "file_controller") and str(params.get("action") or params.get("mode") or "").lower() in ("delete", "purge", "wipe"):
            return True
        if act == "computer_control" and str(params.get("command", "")).lower() in ("shutdown", "restart", "logoff", "empty_recycle_bin"):
            return True
        return False

    def _notify_show(self, req: _PendingAuth) -> None:
        cb = self._gui_callback
        if not cb:
            return
        try:
            cb(req.title, req.details, req.request_id)
        except TypeError:
            try:
                cb(req.title, req.details)
            except Exception as exc:
                print(f"[SafetyGate] GUI prompt error: {exc}")
        except Exception as exc:
            print(f"[SafetyGate] GUI prompt error: {exc}")

    def _notify_hide(self, request_id: str) -> None:
        cb = self._gui_hide_callback
        if not cb:
            return
        try:
            cb(request_id)
        except TypeError:
            try:
                cb()
            except Exception:
                pass
        except Exception:
            pass

    def request_authorization(
        self,
        title: str,
        details: str,
        timeout_seconds: float = 20.0,
        *,
        force: bool = False,
    ) -> bool:
        """
        Requests authorization for a critical action.
        When `system.require_confirmations` is False (default) and `force` is False, proceeds immediately.
        """
        if not force and not self.is_confirmation_enabled():
            return True

        req = _PendingAuth(request_id=uuid.uuid4().hex, title=title, details=details)
        with self._lock:
            self._pending[req.request_id] = req
            is_head = len(self._queue) == 0
            self._queue.append(req.request_id)
        if is_head:
            self._notify_show(req)

        confirmed = req.event.wait(timeout=timeout_seconds)

        next_req: Optional[_PendingAuth] = None
        with self._lock:
            self._pending.pop(req.request_id, None)
            was_head = bool(self._queue and self._queue[0] == req.request_id)
            if req.request_id in self._queue:
                self._queue.remove(req.request_id)
            if was_head and self._queue:
                next_req = self._pending.get(self._queue[0])
            result = req.result if confirmed else False

        self._notify_hide(req.request_id)
        if next_req is not None:
            self._notify_show(next_req)
        return result

    def respond(self, approved: bool, request_id: Optional[str] = None) -> bool:
        """Resolves the targeted (or active head) authorization request safely."""
        with self._lock:
            target_id = request_id or (self._queue[0] if self._queue else None)
            if not target_id or target_id not in self._pending:
                return False
            req = self._pending[target_id]
            req.result = bool(approved)
            req.event.set()
            return True


# Global Singleton instance
GLOBAL_SAFETY_GATE = SafetyGate()
