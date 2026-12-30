"""
JARVIS - Autonomous Memory Tool
Enables the AI cognitive engine to store, recall, update, delete, and list user facts and preferences.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import re

from config import get_user_name
from core.action_registry import ToolExecutionResult
from core.memory_matrix import GLOBAL_MEMORY

_KV_COLON_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _\-]{0,30}):\s+(.+)$")


def _parse_kv(text: str, key: str = "", value: str = "") -> tuple[str, str] | None:
    k_clean = str(key or "").strip()
    v_clean = str(value or "").strip()
    if k_clean and v_clean:
        return k_clean, v_clean
    if "=" in text:
        lhs, _, rhs = text.partition("=")
        lhs, rhs = lhs.strip(), rhs.strip()
        if lhs and rhs and not lhs.lower().startswith(("http", "https")):
            return lhs, rhs
    m = _KV_COLON_RE.match(text)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return None


def memory_manager(
    action: str,
    content: str = "",
    category: str = "preferences",
    key: str = "",
    value: str = "",
    fact_id: int | None = None,
    **kwargs,
) -> ToolExecutionResult:
    """
    Manages long-term personal memory.
    action: 'store', 'recall', 'update', 'delete', 'list'
    category: 'preferences', 'facts', 'identity', 'projects'
    """
    user = get_user_name()
    act = str(action or "").lower().strip()
    text = str(content or "").strip()
    cat = str(category or "preferences").lower().strip()
    if cat == "facts":
        cat = "user_facts"

    if act in ("store", "save", "remember"):
        kv = _parse_kv(text, key=key, value=value)
        if kv and cat in ("preferences", "identity", "projects"):
            k, v = kv
            GLOBAL_MEMORY.remember(k, v, category=cat)
            return ToolExecutionResult(status="done", message=f"Remembered {k}: {v}, {user}.")
        fact_text = text or (f"{key}: {value}".strip(": ") if (key or value) else "")
        if not fact_text:
            return ToolExecutionResult(status="failed", message="No memory content was provided to store.")
        fid = GLOBAL_MEMORY.add_fact(fact_text, category=cat if cat != "user_facts" else "general")
        return ToolExecutionResult(
            status="done",
            message=f"Committed to long-term memory (#{fid}): '{fact_text}', {user}.",
            data={"id": fid},
        )

    elif act in ("update", "modify"):
        kv = _parse_kv(text, key=key, value=value)
        if kv and cat in ("preferences", "identity", "projects"):
            k, v = kv
            GLOBAL_MEMORY.remember(k, v, category=cat)
            return ToolExecutionResult(status="done", message=f"Updated {cat}.{k} to '{v}', {user}.")
        if fact_id is not None and text:
            try:
                fid_int = int(fact_id)
            except (TypeError, ValueError):
                return ToolExecutionResult(status="failed", message=f"Invalid fact_id: {fact_id!r}")
            deleted = GLOBAL_MEMORY.delete_fact(fid_int)
            new_id = GLOBAL_MEMORY.add_fact(text, category=cat if cat != "user_facts" else "general")
            if deleted:
                return ToolExecutionResult(
                    status="done",
                    message=f"Updated memory #{fid_int} -> #{new_id}: '{text}', {user}.",
                    data={"id": new_id},
                )
            return ToolExecutionResult(
                status="done",
                message=f"Fact #{fid_int} was not found; stored as new memory #{new_id}: '{text}', {user}.",
                data={"id": new_id},
            )
        return ToolExecutionResult(status="failed", message="Provide 'key' + 'value' (or 'fact_id' + 'content') to update.")

    elif act in ("delete", "remove", "forget"):
        if fact_id is not None:
            try:
                fid_int = int(fact_id)
            except (TypeError, ValueError):
                return ToolExecutionResult(status="failed", message=f"Invalid fact_id: {fact_id!r}")
            if GLOBAL_MEMORY.delete_fact(fid_int):
                return ToolExecutionResult(status="done", message=f"Deleted memory #{fid_int}, {user}.")
            return ToolExecutionResult(status="failed", message=f"No fact found with id #{fid_int}.")
        needle = (str(key or "").strip() or text).lower()
        if not needle:
            return ToolExecutionResult(status="failed", message="Provide a fact_id, key, or text to delete.")
        snap = GLOBAL_MEMORY.snapshot()
        norm_key = needle.replace(" ", "_")
        if cat in ("preferences", "identity", "projects"):
            cat_map = snap.get(cat, {})
            if isinstance(cat_map, dict) and norm_key in cat_map:
                with GLOBAL_MEMORY._lock:
                    GLOBAL_MEMORY._data.get(cat, {}).pop(norm_key, None)
                GLOBAL_MEMORY.save()
                return ToolExecutionResult(status="done", message=f"Removed '{norm_key}' from {cat}, {user}.")
        facts = snap.get("user_facts", [])
        matches = [f for f in facts if needle in str(f.get("fact", "")).lower()]
        if not matches:
            return ToolExecutionResult(status="failed", message=f"No matching memory found for '{needle}'.")
        removed = 0
        for item in matches:
            if GLOBAL_MEMORY.delete_fact(item.get("id")):
                removed += 1
        return ToolExecutionResult(status="done", message=f"Removed {removed} matching memory record(s), {user}.")

    elif act in ("recall", "search", "find"):
        query = text or str(key or "").strip()
        if not query:
            return ToolExecutionResult(status="failed", message="No query provided for memory recall.")
        results = GLOBAL_MEMORY.recall(query)
        if results:
            msg = f"Found {len(results)} memory record(s):\n" + "\n".join(f"- {r}" for r in results)
            return ToolExecutionResult(status="done", message=msg, data={"results": results})
        return ToolExecutionResult(status="done", message=f"No matching memories found for '{query}', {user}.")

    elif act in ("list", "all", "show"):
        snap = GLOBAL_MEMORY.snapshot()
        sections: list[str] = []
        for cname in ("identity", "preferences", "projects"):
            cmap = snap.get(cname, {})
            if isinstance(cmap, dict) and cmap:
                items = ", ".join(f"{k}: {v}" for k, v in cmap.items())
                sections.append(f"{cname.title()}: {items}")
        facts = snap.get("user_facts", [])
        if facts:
            fact_lines = "\n".join(f"- [#{f.get('id')}] {f.get('fact')}" for f in facts[-15:])
            sections.append(f"Facts ({len(facts)}):\n{fact_lines}")
        if not sections:
            return ToolExecutionResult(status="done", message=f"Memory is currently empty, {user}.")
        return ToolExecutionResult(status="done", message="\n".join(sections), data=snap)

    return ToolExecutionResult(status="failed", message=f"Unknown memory action: '{action}'")


TOOL_DEFINITION = {
    "name": "memory_manager",
    "description": "Stores, recalls, updates, deletes, or lists user memories, preferences, identity, projects, and facts across conversations.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "Action: 'store', 'recall', 'update', 'delete', 'list'"
            },
            "content": {
                "type": "STRING",
                "description": "Fact, preference, or query to recall/delete"
            },
            "key": {
                "type": "STRING",
                "description": "Optional explicit key for structured categories (preferences/identity/projects)"
            },
            "value": {
                "type": "STRING",
                "description": "Optional explicit value for structured categories"
            },
            "fact_id": {
                "type": "INTEGER",
                "description": "Optional numeric fact ID for update/delete"
            },
            "category": {
                "type": "STRING",
                "description": "Category: 'preferences', 'facts', 'identity', 'projects'"
            }
        },
        "required": ["action"]
    },
    "handler": memory_manager
}

TOOL = TOOL_DEFINITION
