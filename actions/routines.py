"""
JARVIS - Autonomous Routines & Briefings Engine
Coordinates daily morning briefings and automated system diagnostics.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

from datetime import datetime

from actions.system_telemetry import get_telemetry_snapshot
from actions.weather_report import weather_action
from actions.web_search import _ddg_news
from config import get_user_name
from core import outcome
from core.action_registry import ToolExecutionResult


def generate_morning_briefing(city: str = "") -> ToolExecutionResult:
    """Compiles a morning briefing using live weather, news, and hardware telemetry."""
    user = get_user_name()
    now = datetime.now()
    time_str = now.strftime("%I:%M %p")
    date_str = now.strftime("%A, %B %d")

    wx_res = weather_action(city=str(city or "").strip())
    w_desc = wx_res.message if wx_res.status == "done" else "Weather data currently unavailable."

    try:
        news_items = _ddg_news("top world news today", max_results=3) or []
    except Exception:
        news_items = []
    headlines = [f"- {item.get('title', '').strip()}" for item in news_items if item.get("title")]
    headline_block = outcome.untrusted("web", "\n".join(headlines)) if headlines else "- No headlines fetched right now."

    tele = get_telemetry_snapshot()
    cpu_p = tele["cpu_percent"]
    ram_p = tele["ram_percent"]

    briefing = (
        f"Good day, {user}. It's {time_str} on {date_str}.\n\n"
        f"Weather: {w_desc}\n\n"
        f"News Briefing:\n{headline_block}\n\n"
        f"Hardware Status: CPU load is at {cpu_p}%, RAM utilization is at {ram_p}%."
    )

    return ToolExecutionResult(
        status="done",
        message=briefing,
        data={"time": time_str, "weather": wx_res.data, "headlines": headlines},
    )


# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================


def routines(routine_type: str, city: str = "") -> ToolExecutionResult:
    """Executes or configures automated routines: 'morning_briefing', 'health_check', 'enable_startup_briefing', 'disable_startup_briefing'."""
    user = get_user_name()
    r_type = str(routine_type or "").lower().strip()
    if r_type in ("morning_briefing", "briefing", "daily_summary"):
        return generate_morning_briefing(city)
    elif r_type in ("health_check", "diagnostic"):
        tele = get_telemetry_snapshot()
        msg = (
            f"System Diagnostic: CPU {tele['cpu_percent']}%, RAM {tele['ram_percent']}%, "
            f"Disk free {tele['disk_free_gb']} GB. Ready, {user}."
        )
        return ToolExecutionResult(status="done", message=msg, data=tele)
    elif r_type in ("disable_startup_briefing", "startup_briefing_off", "off"):
        from core.routines.desktop import mirror_brief_switch, set_builtin_enabled
        mirror_brief_switch(False)
        set_builtin_enabled("briefing", False)
        return ToolExecutionResult(
            status="done",
            message=f"Turned off the startup news & morning briefing, {user}. JARVIS won't read world news automatically on launch anymore.",
            data={"startup_briefing": False},
        )
    elif r_type in ("enable_startup_briefing", "startup_briefing_on", "on"):
        from core.routines.desktop import mirror_brief_switch, set_builtin_enabled
        mirror_brief_switch(True)
        set_builtin_enabled("briefing", True)
        return ToolExecutionResult(
            status="done",
            message=f"Enabled the startup morning briefing, {user}. JARVIS will brief you automatically on launch.",
            data={"startup_briefing": True},
        )

    return ToolExecutionResult(status="failed", message=f"Unknown routine type: '{routine_type}'")


TOOL_DEFINITION = {
    "name": "routines",
    "description": (
        "Runs daily morning briefings or system health checks, OR enables/disables automatic "
        "startup world news & morning briefing ('enable_startup_briefing' / 'disable_startup_briefing')."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "routine_type": {
                "type": "STRING",
                "description": "Routine: 'morning_briefing', 'health_check', 'enable_startup_briefing', or 'disable_startup_briefing'"
            },
            "city": {
                "type": "STRING",
                "description": "Optional city for weather forecast"
            }
        },
        "required": ["routine_type"]
    },
    "handler": routines
}
