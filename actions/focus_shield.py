"""
JARVIS - Focus Shield Tool
Starts, extends, stops, and inspects distraction-guarded timed focus/study sessions.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

from config import get_user_name
from core.action_registry import ToolExecutionResult
from core.focus_shield import GLOBAL_FOCUS


def focus_shield(
    action: str = "start",
    minutes: int = 25,
    label: str = "Focus",
    auto_minimize: bool = True,
) -> ToolExecutionResult:
    """Controls JARVIS's Focus Shield live countdown pill & distraction blocker."""
    act = str(action or "start").strip().lower()
    user = get_user_name()

    if act in ("start", "begin", "enable", "on"):
        st = GLOBAL_FOCUS.start(minutes=minutes, label=label, auto_minimize=auto_minimize)
        mins = max(1, int(minutes or 25))
        return ToolExecutionResult(
            status="done",
            message=(
                f"{st['label']} Focus Shield active for {mins} minutes, {user}. "
                "Your Dynamic Island is tracking the countdown and holding distracting windows & non-urgent popups."
            ),
            data=st,
        )

    if act in ("stop", "end", "off", "disable", "cancel"):
        res = GLOBAL_FOCUS.stop(reason="user")
        if not res.get("was_active"):
            return ToolExecutionResult(status="done", message=f"Focus Shield wasn't running right now, {user}.")
        held = int(res.get("suppressed_alerts") or 0)
        extra = f" {held} alert(s) were held while you focused." if held else ""
        return ToolExecutionResult(
            status="done",
            message=f"Ended {res.get('label', 'Focus')} Shield, {user}.{extra}",
            data=res,
        )

    if act in ("extend", "add", "plus"):
        ok, st = GLOBAL_FOCUS.extend(minutes=minutes)
        if not ok:
            return ToolExecutionResult(status="failed", message=f"Focus Shield isn't active right now, {user}.")
        rem_m = max(1, int(st["remaining_seconds"]) // 60)
        return ToolExecutionResult(
            status="done",
            message=f"Added {int(minutes)} minutes — {rem_m} minutes remaining in {st['label']}, {user}.",
            data=st,
        )

    if act in ("status", "check"):
        st = GLOBAL_FOCUS.status()
        if not st["active"]:
            return ToolExecutionResult(status="done", message=f"Focus Shield is currently OFF, {user}.", data=st)
        rem_s = int(st["remaining_seconds"])
        return ToolExecutionResult(
            status="done",
            message=f"{st['label']} Focus Shield active: {rem_s // 60}m {rem_s % 60}s left, {user}.",
            data=st,
        )

    return ToolExecutionResult(status="failed", message=f"Unknown focus_shield action: '{action}'")


TOOL_DEFINITION = {
    "name": "focus_shield",
    "description": (
        "Starts, extends, stops, or checks a timed Focus Shield / Pomodoro session (e.g. '50 minute study mode', "
        "'start 30m coding focus', 'stop focus mode'). Shows a live countdown pill in Dynamic Island, "
        "silences casual popups, and minimizes distracting apps."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "Action: 'start', 'stop', 'extend', or 'status'",
            },
            "minutes": {
                "type": "INTEGER",
                "description": "Duration in minutes (1-240, default 25) for 'start' or 'extend'.",
            },
            "label": {
                "type": "STRING",
                "description": "Short session label shown on the Dynamic Island (e.g. 'Study', 'Coding', 'JEE Prep').",
            },
            "auto_minimize": {
                "type": "BOOLEAN",
                "description": "Automatically minimize distracting windows (Instagram, Netflix, games) while active (default true).",
            },
        },
        "required": ["action"],
    },
    "handler": focus_shield,
}

TOOL = TOOL_DEFINITION
