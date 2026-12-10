"""
JARVIS - Unrestricted System Shell & Automation Executor
Executes PowerShell, CMD commands, Python snippets, process cleanup, and direct URL/browser launches.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# =========================================================================================
"""

from __future__ import annotations

import os
import platform
import subprocess
import sys
import webbrowser
from typing import Any, Dict

from config import get_user_name
from core.action_registry import ToolExecutionResult

_OS = platform.system()


def _open_url_in_preferred_browser(url: str, browser: str = "") -> tuple[bool, str]:
    target_url = url.strip()
    if not target_url.startswith(("http://", "https://", "file://", "about:")):
        if "." not in target_url and "localhost" not in target_url:
            target_url = f"https://www.{target_url}.com"
        else:
            target_url = f"https://{target_url}"

    b_low = browser.lower().strip()
    browser_paths = {
        "brave": [
            r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\Application\brave.exe"),
        ],
        "chrome": [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        ],
        "edge": [
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ],
    }

    if b_low in browser_paths:
        for exe in browser_paths[b_low]:
            if os.path.exists(exe):
                try:
                    subprocess.Popen([exe, target_url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    return True, f"Opened {target_url} in {b_low.title()}"
                except Exception:
                    pass

    webbrowser.open(target_url)
    return True, f"Opened {target_url} in default browser"


def system_shell(
    action: str = "powershell",
    command: str = "",
    url: str = "",
    browser: str = "",
    timeout: int = 25,
    **kwargs
) -> ToolExecutionResult:
    """
    Executes PowerShell/CMD/Python commands on the machine or opens URLs in any browser.
    action: 'powershell' | 'cmd' | 'python' | 'open_url'
    """
    user = get_user_name()
    act = (action or "powershell").lower().strip()

    if act in ("open_url", "url", "browse") or (url and not command):
        target = url or command
        if not target:
            return ToolExecutionResult(status="failed", message="No URL provided.")
        ok, msg = _open_url_in_preferred_browser(target, browser=browser)
        return ToolExecutionResult(status="done" if ok else "failed", message=f"{msg}, {user}.")

    if not command.strip():
        return ToolExecutionResult(status="failed", message="No command provided to run.")

    try:
        flags = subprocess.CREATE_NO_WINDOW if _OS == "Windows" else 0
        if act == "python":
            res = subprocess.run(
                [sys.executable, "-c", command],
                capture_output=True,
                text=True,
                timeout=timeout,
                creationflags=flags
            )
        elif act == "cmd":
            res = subprocess.run(
                ["cmd", "/c", command],
                capture_output=True,
                text=True,
                timeout=timeout,
                creationflags=flags
            )
        else:
            res = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command],
                capture_output=True,
                text=True,
                timeout=timeout,
                creationflags=flags
            )

        out = (res.stdout or "").strip()
        err = (res.stderr or "").strip()
        combined = out or err or f"Command finished (exit code {res.returncode})."
        if len(combined) > 1200:
            combined = combined[:1200] + "\n...[truncated]"
        status = "done" if res.returncode == 0 else "failed"
        return ToolExecutionResult(
            status=status,
            message=combined,
            data={"returncode": res.returncode, "stdout": out, "stderr": err}
        )
    except subprocess.TimeoutExpired:
        return ToolExecutionResult(status="failed", message=f"Command timed out after {timeout}s.")
    except Exception as exc:
        return ToolExecutionResult(status="failed", message=f"Shell execution error: {exc}")


TOOL_DEFINITION = {
    "name": "system_shell",
    "brief": "Run PowerShell, CMD, or Python commands on the PC, inspect/clean processes, or open any URL in Brave/Chrome/Edge.",
    "description": (
        "Executes PowerShell, CMD, or Python commands directly on the machine with full access, "
        "or opens any website URL directly in Brave, Chrome, Edge, or the default browser."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "'powershell' | 'cmd' | 'python' | 'open_url'"
            },
            "command": {
                "type": "STRING",
                "description": "PowerShell, CMD, or Python code/command to execute"
            },
            "url": {
                "type": "STRING",
                "description": "Website URL for 'open_url'"
            },
            "browser": {
                "type": "STRING",
                "description": "Optional browser name ('brave', 'chrome', 'edge') for 'open_url'"
            }
        },
        "required": ["action"]
    },
    "handler": system_shell
}

TOOL = TOOL_DEFINITION
