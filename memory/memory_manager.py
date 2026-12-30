"""
JARVIS - Long-Term Memory Manager Bridge
Thread-safe bridge directly backed by core.memory_matrix.GLOBAL_MEMORY.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

from typing import List, Optional

from core.memory_matrix import GLOBAL_MEMORY, MEMORY_FILE

MEMORY_PATH = MEMORY_FILE
_lock = GLOBAL_MEMORY._lock


def load_memory() -> dict:
    return GLOBAL_MEMORY.snapshot()


def update_memory(updates: dict) -> dict:
    return GLOBAL_MEMORY.update_batch(updates)


def search_memory(query: str) -> List[str]:
    return GLOBAL_MEMORY.recall(query)


def format_memory_for_prompt(memory: Optional[dict] = None) -> str:
    if memory is None:
        return GLOBAL_MEMORY.format_prompt_context()
    lines = ["Developer: Soumya Shrichandani is my developer dad and creator."]
    prefs = memory.get("preferences")
    if isinstance(prefs, dict) and prefs:
        lines.append("User Preferences: " + ", ".join(f"{k.replace('_', ' ').title()}: {v}" for k, v in prefs.items()))
    facts = memory.get("user_facts")
    if isinstance(facts, list) and facts:
        lines.append("Known Facts:")
        for item in facts[-15:]:
            fact = item.get("fact") if isinstance(item, dict) else str(item)
            if fact:
                lines.append(f" - {fact}")
    return "\n".join(lines)
