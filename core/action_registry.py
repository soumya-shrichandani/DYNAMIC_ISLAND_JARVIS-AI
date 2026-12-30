"""
JARVIS - Action Registry & Tool Dispatcher
Thread-safe auto-discovery of actions and plugins with strict parameter filtering.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import copy
import importlib.util
import inspect
import re
import sys
import threading
import traceback
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

_SKIP_ALIASES = frozenset({"open_app", "web_intel", "messaging"})
_LEGACY_ERROR_PREFIXES = ("error:", "failed:", "could not", "couldn't", "unable to", "not found")


@dataclass
class ToolExecutionResult:
    status: str  # "done", "unverified", "failed", "started"
    message: str
    data: Optional[Any] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "message": self.message,
            "data": self.data
        }


@dataclass
class RegisteredTool:
    name: str
    description: str
    parameters: Dict[str, Any]
    handler: Callable
    source_file: str
    is_plugin: bool = False
    brief: str = ""


class ActionRegistry:
    """Discovers, validates, and dispatches calls to autonomous action modules."""

    def __init__(self):
        self._lock = threading.RLock()
        self._tools: Dict[str, RegisteredTool] = {}
        self._actions_dir = Path(__file__).resolve().parent.parent / "actions"
        self._plugins_dir = Path(__file__).resolve().parent.parent / "plugins"

    def register_tool(
        self,
        name: str,
        description: str,
        parameters: Dict[str, Any],
        handler: Callable,
        source_file: str = "inline",
        is_plugin: bool = False,
        brief: str = ""
    ) -> None:
        """Manually registers a tool definition."""
        with self._lock:
            self._tools[name] = RegisteredTool(
                name=name,
                description=description,
                parameters=parameters,
                handler=handler,
                source_file=source_file,
                is_plugin=is_plugin,
                brief=brief
            )

    def discover_all(self) -> int:
        """Scans actions/ and plugins/ directories for TOOL_DEFINITION or TOOL declarations."""
        with self._lock:
            self._tools.clear()
            count = 0
            count += self._scan_directory(self._actions_dir, is_plugin=False)
            count += self._scan_directory(self._plugins_dir, is_plugin=True)
            return count

    def _scan_directory(self, dir_path: Path, is_plugin: bool) -> int:
        found = 0
        if not dir_path.exists():
            return 0

        for file_path in sorted(dir_path.glob("*.py")):
            if file_path.name.startswith(("_", ".")):
                continue
            try:
                mod_name = f"dynamic_{dir_path.name}_{file_path.stem}"
                spec = importlib.util.spec_from_file_location(mod_name, file_path)
                if not spec or not spec.loader:
                    continue
                module = importlib.util.module_from_spec(spec)
                sys.modules[mod_name] = module
                spec.loader.exec_module(module)

                defn = getattr(module, "TOOL_DEFINITION", None) or getattr(module, "TOOL", None)
                items = [defn] if isinstance(defn, dict) else (defn if isinstance(defn, list) else [])
                for sub in items:
                    if isinstance(sub, dict) and "name" in sub and "handler" in sub:
                        self.register_tool(
                            name=sub["name"],
                            description=sub.get("description", ""),
                            parameters=sub.get("parameters", {"type": "OBJECT", "properties": {}}),
                            handler=sub["handler"],
                            source_file=str(file_path),
                            is_plugin=is_plugin,
                            brief=sub.get("brief", "")
                        )
                        found += 1
            except Exception as exc:
                print(f"[ActionRegistry] Error scanning {file_path.name}: {exc}")
        return found

    def get_tool(self, name: str) -> Optional[RegisteredTool]:
        with self._lock:
            return self._tools.get(name)

    def list_tools(self) -> List[RegisteredTool]:
        with self._lock:
            return list(self._tools.values())

    def _lowercase_schema_types(self, node: Any) -> Any:
        if isinstance(node, dict):
            out = {}
            for k, v in node.items():
                if k == "type" and isinstance(v, str):
                    out[k] = v.lower()
                else:
                    out[k] = self._lowercase_schema_types(v)
            return out
        if isinstance(node, list):
            return [self._lowercase_schema_types(x) for x in node]
        return node

    def export_gemini_declarations(self) -> List[Dict[str, Any]]:
        """Converts registered tools to crisp Gemini FunctionDeclaration format for low latency."""
        decls = []
        for tool in self.list_tools():
            if tool.name in _SKIP_ALIASES:
                continue
            desc = (tool.brief or tool.description or "").strip()
            if len(desc) > 220:
                desc = desc[:217].rsplit(" ", 1)[0] + "..."
            params = copy.deepcopy(tool.parameters)
            props = params.get("properties") if isinstance(params, dict) else None
            if isinstance(props, dict):
                for p_name, p_schema in props.items():
                    if isinstance(p_schema, dict) and isinstance(p_schema.get("description"), str):
                        limit = 160 if p_name in ("action", "command") else 100
                        p_desc = p_schema["description"].strip()
                        if len(p_desc) > limit:
                            p_schema["description"] = p_desc[:limit - 3].rsplit(" ", 1)[0] + "..."
            decls.append({
                "name": tool.name,
                "description": desc,
                "parameters": params
            })
        return decls

    def export_openai_tools(self) -> List[Dict[str, Any]]:
        """Converts registered tools to OpenAI tools standard schema (lowercase JSON Schema types)."""
        tools = []
        for tool in self.list_tools():
            if tool.name in _SKIP_ALIASES:
                continue
            tools.append({
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": self._lowercase_schema_types(copy.deepcopy(tool.parameters))
                }
            })
        return tools

    def execute_tool(
        self,
        name: str,
        arguments: Optional[Dict[str, Any]],
        context: Optional[Dict[str, Any]] = None,
        *,
        internal: bool = False,
    ) -> ToolExecutionResult:
        """Executes a tool by name with safe parameter filtering and outcome normalization."""
        with self._lock:
            if not self._tools:
                self.discover_all()
            tool = self._tools.get(name)

        if not tool:
            return ToolExecutionResult(
                status="failed",
                message=f"Action '{name}' is not recognized in JARVIS registry."
            )

        args_in = arguments if isinstance(arguments, dict) else {}
        # External/LLM callers cannot pass underscore-prefixed internal flags or undeclared args.
        declared_props = (tool.parameters.get("properties") or {}) if isinstance(tool.parameters, dict) else {}
        if internal:
            safe_args = dict(args_in)
        else:
            safe_args = {
                k: v for k, v in args_in.items()
                if not str(k).startswith("_") and (not declared_props or k in declared_props)
            }

        try:
            handler = tool.handler
            sig = inspect.signature(handler)
            kw: Dict[str, Any] = {}
            for param_name, param in sig.parameters.items():
                if param.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD):
                    continue
                if context and param_name in context:
                    kw[param_name] = context[param_name]
                elif param_name == "parameters":
                    kw["parameters"] = safe_args
                elif param_name in safe_args:
                    kw[param_name] = safe_args[param_name]

            if any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()):
                for k, v in safe_args.items():
                    if k not in kw:
                        kw[k] = v

            res = handler(**kw)
            if isinstance(res, ToolExecutionResult):
                return res
            if isinstance(res, dict) and "status" in res:
                return ToolExecutionResult(
                    status=str(res.get("status", "done")),
                    message=str(res.get("message", "Executed successfully")),
                    data=res.get("data")
                )
            if isinstance(res, str):
                st = "done"
                msg = res
                low = res.strip().lower()
                if res.startswith("status=failed"):
                    st = "failed"
                    m = re.search(r'reason="([^"]+)"', res)
                    if m:
                        msg = m.group(1)
                elif res.startswith("status=unverified"):
                    st = "unverified"
                    m = re.search(r'(?:reason|message)="([^"]+)"', res)
                    if m:
                        msg = m.group(1)
                elif res.startswith("status=started"):
                    st = "started"
                    m = re.search(r'(?:reason|message)="([^"]+)"', res)
                    if m:
                        msg = m.group(1)
                elif res.startswith("status=done"):
                    st = "done"
                    m = re.search(r'(?:message|detail)="([^"]+)"', res)
                    if m:
                        msg = m.group(1)
                elif low.startswith(_LEGACY_ERROR_PREFIXES):
                    st = "failed"
                return ToolExecutionResult(status=st, message=msg, data=res)
            return ToolExecutionResult(
                status="done",
                message=str(res) if res is not None else "Operation completed.",
                data=res
            )
        except Exception as exc:
            traceback.print_exc()
            return ToolExecutionResult(
                status="failed",
                message=f"Error executing action '{name}': {exc}"
            )


# Global Singleton instance
GLOBAL_REGISTRY = ActionRegistry()
