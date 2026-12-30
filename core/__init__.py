"""
JARVIS - Core Package
Lazy exports to avoid import-time disk I/O, HTTP sessions, and background threads.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

__all__ = [
    "GLOBAL_REGISTRY",
    "GLOBAL_ENGINE",
    "GLOBAL_LLM",
    "GLOBAL_MEMORY",
    "GLOBAL_SAFETY_GATE",
    "GLOBAL_STT",
    "GLOBAL_UNDO",
    "GLOBAL_VOICE",
    "GLOBAL_WAKE",
]


def __getattr__(name: str):
    if name == "GLOBAL_REGISTRY":
        from core.action_registry import GLOBAL_REGISTRY
        return GLOBAL_REGISTRY
    if name == "GLOBAL_ENGINE":
        from core.engine import GLOBAL_ENGINE
        return GLOBAL_ENGINE
    if name == "GLOBAL_LLM":
        from core.llm_matrix import GLOBAL_LLM
        return GLOBAL_LLM
    if name == "GLOBAL_MEMORY":
        from core.memory_matrix import GLOBAL_MEMORY
        return GLOBAL_MEMORY
    if name == "GLOBAL_SAFETY_GATE":
        from core.safety_gate import GLOBAL_SAFETY_GATE
        return GLOBAL_SAFETY_GATE
    if name == "GLOBAL_STT":
        from core.stt_engine import GLOBAL_STT
        return GLOBAL_STT
    if name == "GLOBAL_UNDO":
        from core.undo_system import GLOBAL_UNDO
        return GLOBAL_UNDO
    if name == "GLOBAL_VOICE":
        from core.voice_engine import GLOBAL_VOICE
        return GLOBAL_VOICE
    if name == "GLOBAL_WAKE":
        from core.wake_word import GLOBAL_WAKE
        return GLOBAL_WAKE
    raise AttributeError(f"module 'core' has no attribute {name!r}")
