"""
JARVIS - Long-Term Memory Manager Bridge
Unifies memory_manager calls directly with core.memory_matrix.GLOBAL_MEMORY.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# =========================================================================================
"""

from __future__ import annotations

import threading
from core.memory_matrix import GLOBAL_MEMORY, MEMORY_FILE

MEMORY_PATH = MEMORY_FILE
_lock = threading.Lock()


def load_memory() -> dict:
    GLOBAL_MEMORY.load()
    return dict(GLOBAL_MEMORY._data)


def update_memory(updates: dict) -> dict:
    if isinstance(updates, dict):
        for cat, items in updates.items():
            if isinstance(items, dict):
                for k, v in items.items():
                    GLOBAL_MEMORY.remember(str(k), str(v), category=str(cat))
            elif isinstance(items, str):
                GLOBAL_MEMORY.add_fact(items, category=str(cat))
    return dict(GLOBAL_MEMORY._data)


def format_memory_for_prompt(memory: dict | None = None) -> str:
    return GLOBAL_MEMORY.format_prompt_context()
