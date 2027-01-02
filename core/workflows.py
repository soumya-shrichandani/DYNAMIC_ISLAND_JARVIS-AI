"""
JARVIS - One-Word Custom Workflows Engine
Stores and executes reusable multi-step user modes (e.g. 'study mode', 'coding mode',
'gaming mode') as atomic JSON sequences of existing registered JARVIS tools.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import copy
from pathlib import Path
import threading
from typing import Any, Dict, List, Optional, Tuple

from core.atomic_io import read_json, write_json

WORKFLOWS_FILE = Path(__file__).resolve().parent.parent / "memory" / "workflows.json"
_LOCK = threading.RLock()

BUILTIN_WORKFLOWS: Dict[str, Dict[str, Any]] = {
    "study mode": {
        "name": "Study Mode",
        "aliases": ["study mode", "padhai mode", "focus mode"],
        "description": "Lowers volume to 35% and starts a 45-minute Study Focus Shield.",
        "steps": [
            {"tool": "computer_control", "args": {"command": "set_volume", "value": 35}},
            {"tool": "focus_shield", "args": {"action": "start", "minutes": 45, "label": "Study"}},
        ],
    },
    "coding mode": {
        "name": "Coding Mode",
        "aliases": ["coding mode", "dev mode", "code mode"],
        "description": "Opens VS Code, sets volume to 30%, and starts a 60-minute Coding Focus Shield.",
        "steps": [
            {"tool": "app_launcher", "args": {"action": "open", "app_name": "vscode"}},
            {"tool": "computer_control", "args": {"command": "set_volume", "value": 30}},
            {"tool": "focus_shield", "args": {"action": "start", "minutes": 60, "label": "Coding"}},
        ],
    },
    "gaming mode": {
        "name": "Gaming Mode",
        "aliases": ["gaming mode", "game mode"],
        "description": "Boosts volume to 75%, brightness to 90%, and starts a distraction-free block.",
        "steps": [
            {"tool": "computer_control", "args": {"command": "set_volume", "value": 75}},
            {"tool": "computer_control", "args": {"command": "set_brightness", "value": 90}},
        ],
    },
    "chill mode": {
        "name": "Chill Mode",
        "aliases": ["chill mode", "relax mode"],
        "description": "Ends Focus Shield, sets brightness to 65% and volume to 45%.",
        "steps": [
            {"tool": "focus_shield", "args": {"action": "stop"}},
            {"tool": "computer_control", "args": {"command": "set_brightness", "value": 65}},
            {"tool": "computer_control", "args": {"command": "set_volume", "value": 45}},
        ],
    },
}


def _norm_key(name: str) -> str:
    return " ".join(str(name or "").strip().lower().split())


def _load_all() -> Dict[str, Dict[str, Any]]:
    with _LOCK:
        merged = copy.deepcopy(BUILTIN_WORKFLOWS)
        raw = read_json(WORKFLOWS_FILE, default=None)
        if isinstance(raw, dict):
            for k, v in raw.items():
                if isinstance(v, dict) and isinstance(v.get("steps"), list):
                    merged[_norm_key(k)] = v
        return merged


def list_workflows() -> List[Dict[str, Any]]:
    return list(_load_all().values())


def find_workflow(phrase: str) -> Optional[Dict[str, Any]]:
    target = _norm_key(phrase)
    if not target:
        return None
    data = _load_all()
    if target in data:
        return data[target]
    for wf in data.values():
        aliases = [_norm_key(a) for a in (wf.get("aliases") or [])]
        if target == _norm_key(wf.get("name", "")) or target in aliases:
            return wf
    return None


def save_workflow(
    name: str,
    steps: List[Dict[str, Any]],
    *,
    aliases: Optional[List[str]] = None,
    description: str = "",
) -> Tuple[bool, str]:
    key = _norm_key(name)
    if not key:
        return False, "Workflow name cannot be empty."
    clean_steps: List[Dict[str, Any]] = []
    for st in (steps or [])[:12]:
        if not isinstance(st, dict):
            continue
        t_name = str(st.get("tool") or "").strip()
        args = st.get("args") if isinstance(st.get("args"), dict) else {}
        if not t_name or t_name == "custom_workflow":
            continue
        clean_steps.append({"tool": t_name, "args": dict(args)})
    if not clean_steps:
        return False, "Provide at least one valid tool step for the workflow."

    alias_list = [_norm_key(a) for a in (aliases or [key]) if _norm_key(a)]
    if key not in alias_list:
        alias_list.insert(0, key)

    with _LOCK:
        existing = read_json(WORKFLOWS_FILE, default={})
        if not isinstance(existing, dict):
            existing = {}
        existing[key] = {
            "name": str(name).strip().title(),
            "aliases": alias_list,
            "description": str(description or f"Runs {len(clean_steps)} automated step(s).").strip(),
            "steps": clean_steps,
        }
        write_json(WORKFLOWS_FILE, existing, private=True)
    return True, f"Saved workflow '{name}' with {len(clean_steps)} step(s)."


def delete_workflow(name: str) -> Tuple[bool, str]:
    key = _norm_key(name)
    if not key:
        return False, "Specify workflow name to delete."
    with _LOCK:
        existing = read_json(WORKFLOWS_FILE, default={})
        if not isinstance(existing, dict) or key not in existing:
            return False, f"No custom workflow named '{name}' found."
        existing.pop(key, None)
        write_json(WORKFLOWS_FILE, existing, private=True)
    return True, f"Deleted custom workflow '{name}'."


def run_workflow_steps(wf: Dict[str, Any]) -> Dict[str, Any]:
    """Executes every step in `wf['steps']` cleanly via GLOBAL_REGISTRY and tracks honest outcomes."""
    from core.action_registry import GLOBAL_REGISTRY

    results: List[Dict[str, str]] = []
    for step in wf.get("steps") or []:
        t_name = str(step.get("tool") or "").strip()
        args = dict(step.get("args") or {})
        res = GLOBAL_REGISTRY.execute_tool(t_name, args, context={})
        results.append({"tool": t_name, "status": res.status, "message": res.message})

    done_c = sum(1 for r in results if r["status"] == "done")
    fail_c = sum(1 for r in results if r["status"] == "failed")
    unv_c = sum(1 for r in results if r["status"] == "unverified")
    return {
        "name": wf.get("name", "Workflow"),
        "steps": results,
        "done": done_c,
        "failed": fail_c,
        "unverified": unv_c,
    }
