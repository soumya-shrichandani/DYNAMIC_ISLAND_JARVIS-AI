"""
JARVIS - Custom Workflows Action Tool
Lets the user save, list, delete, and launch multi-step modes with one phrase
(e.g. 'study mode', 'coding mode', 'gaming mode', or user-taught custom modes).

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from config import get_user_name
from core.action_registry import ToolExecutionResult
from core import workflows as wf_mgr


def custom_workflow(
    action: str = "run",
    name: str = "",
    steps: Optional[List[Dict[str, Any]]] = None,
    aliases: Optional[List[str]] = None,
    description: str = "",
) -> ToolExecutionResult:
    """Runs, creates/saves, lists, or deletes one-word custom JARVIS workflows."""
    act = str(action or "run").strip().lower()
    user = get_user_name()

    if act in ("list", "show", "all"):
        items = wf_mgr.list_workflows()
        lines = [f"• {w['name']}: {w.get('description', '')}" for w in items]
        return ToolExecutionResult(
            status="done",
            message=f"Available workflows, {user}:\n" + "\n".join(lines),
            data={"workflows": [w["name"] for w in items]},
        )

    if act in ("save", "create", "add", "teach", "set"):
        ok, msg = wf_mgr.save_workflow(
            name=name,
            steps=steps or [],
            aliases=aliases,
            description=description,
        )
        return ToolExecutionResult(status="done" if ok else "failed", message=msg)

    if act in ("delete", "remove"):
        ok, msg = wf_mgr.delete_workflow(name)
        return ToolExecutionResult(status="done" if ok else "failed", message=msg)

    if act in ("run", "start", "activate", "trigger"):
        wf = wf_mgr.find_workflow(name)
        if wf is None:
            return ToolExecutionResult(
                status="failed",
                message=f"No workflow named '{name}' found, {user}. Tell me its steps to save it first!",
            )
        summary = wf_mgr.run_workflow_steps(wf)
        total = len(summary["steps"])
        if summary["failed"] > 0:
            failed_tools = ", ".join(s["tool"] for s in summary["steps"] if s["status"] == "failed")
            return ToolExecutionResult(
                status="failed" if summary["done"] == 0 else "unverified",
                message=(
                    f"Ran {wf['name']} ({summary['done']}/{total} steps succeeded; "
                    f"{summary['failed']} failed: {failed_tools}), {user}."
                ),
                data=summary,
            )
        return ToolExecutionResult(
            status="done",
            message=f"Activated {wf['name']}, {user} — ran all {total} steps ({wf.get('description', '')}).",
            data=summary,
        )

    return ToolExecutionResult(status="failed", message=f"Unknown custom_workflow action: '{action}'")


TOOL_DEFINITION = {
    "name": "custom_workflow",
    "description": (
        "Runs, creates, lists, or deletes one-word custom workflows/modes (e.g. 'study mode', 'coding mode', "
        "'gaming mode', 'chill mode', or user-taught routines like 'whenever I say morning prep, open Chrome, "
        "set volume 40%, and start focus shield')."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "Action: 'run', 'save', 'list', or 'delete'",
            },
            "name": {
                "type": "STRING",
                "description": "Workflow trigger name (e.g. 'coding mode', 'study mode').",
            },
            "steps": {
                "type": "ARRAY",
                "description": (
                    "For action='save': list of ordered tool calls, each like "
                    "{'tool': '<tool_name>', 'args': {<tool_args>}}."
                ),
                "items": {"type": "OBJECT"},
            },
            "aliases": {
                "type": "ARRAY",
                "description": "Optional alternative trigger phrases.",
                "items": {"type": "STRING"},
            },
            "description": {
                "type": "STRING",
                "description": "Short summary of what this workflow does.",
            },
        },
        "required": ["action"],
    },
    "handler": custom_workflow,
}

TOOL = TOOL_DEFINITION
