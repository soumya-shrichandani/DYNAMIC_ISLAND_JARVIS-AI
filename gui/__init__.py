"""
JARVIS - GUI Interface Package (Dynamic Island Edition)
# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# =========================================================================================
"""

from __future__ import annotations

__all__ = ["JarvisDynamicIsland"]


def __getattr__(name: str):
    if name == "JarvisDynamicIsland":
        from gui.dynamic_island import JarvisDynamicIsland
        return JarvisDynamicIsland
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
