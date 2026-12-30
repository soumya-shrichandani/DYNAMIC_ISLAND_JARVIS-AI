"""
JARVIS - Rollback & Undo Stack Engine
Thread-safe unified undo stack for reversible assistant operations.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Callable, List, Optional


@dataclass
class UndoAction:
    action_type: str
    description: str
    timestamp: float
    undo_handler: Callable[[], bool]


class UndoSystem:
    """Thread-safe undo stack of recent reversible operations."""

    def __init__(self, max_history: int = 50):
        self._stack: List[UndoAction] = []
        self._max_history = max_history
        self._lock = threading.Lock()

    def push(self, action_type: str, description: str, undo_handler: Callable[[], bool]) -> None:
        """Pushes an undoable action to the stack."""
        item = UndoAction(
            action_type=action_type,
            description=description,
            timestamp=time.time(),
            undo_handler=undo_handler
        )
        with self._lock:
            self._stack.append(item)
            if len(self._stack) > self._max_history:
                self._stack.pop(0)

    def pop_and_undo(self) -> tuple[bool, str]:
        """Reverses the most recent action on the stack."""
        with self._lock:
            if not self._stack:
                return False, "Nothing to undo right now — the undo stack is empty."
            last_action = self._stack.pop()
        try:
            result = last_action.undo_handler()
            if result is True or (isinstance(result, str) and not result.lower().startswith(("failed", "status=failed", "could not"))):
                return True, f"Reverted: {last_action.description}"
            return False, f"Failed to revert: {last_action.description}"
        except Exception as exc:
            return False, f"Error while undoing '{last_action.description}': {exc}"

    def peek_last(self) -> Optional[str]:
        """Returns the description of the top undo item."""
        with self._lock:
            return self._stack[-1].description if self._stack else None

    def clear(self) -> None:
        """Clears all pending undo operations."""
        with self._lock:
            self._stack.clear()


# Global Singleton instance
GLOBAL_UNDO = UndoSystem()
