"""
JARVIS - System Shell & Automation Executor
Executes PowerShell, CMD/POSIX shell commands, Python snippets, and safe http(s) URL launches.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
import webbrowser
from typing import List

from config import get_user_name
from core import outcome, safe_http
from core.action_registry import ToolExecutionResult

_OS = platform.system()


def _find_browser_exe(browser: str) -> str | None:
    b_low = (browser or "").lower().strip()
    if not b_low:
        return None
    which_map = {
        "brave": ("brave-browser", "brave", "brave.exe"),
        "chrome": ("google-chrome", "chrome", "chrome.exe"),
        "edge": ("microsoft-edge", "msedge", "msedge.exe"),
        "firefox": ("firefox", "firefox.exe"),
    }
    for bin_name in which_map.get(b_low, (b_low,)):
        found = shutil.which(bin_name)
        if found:
            return found

    if _OS == "Windows":
        pf = os.environ.get("ProgramFiles", "")
        pf86 = os.environ.get("ProgramFiles(x86)", "")
        local = os.environ.get("LOCALAPPDATA", "")
        cands: List[str] = []
        if b_low == "brave":
            if pf: cands.append(os.path.join(pf, r"BraveSoftware\Brave-Browser\Application\brave.exe"))
            if local: cands.append(os.path.join(local, r"BraveSoftware\Brave-Browser\Application\brave.exe"))
        elif b_low == "chrome":
            if pf: cands.append(os.path.join(pf, r"Google\Chrome\Application\chrome.exe"))
            if local: cands.append(os.path.join(local, r"Google\Chrome\Application\chrome.exe"))
        elif b_low == "edge":
            if pf86: cands.append(os.path.join(pf86, r"Microsoft\Edge\Application\msedge.exe"))
            if pf: cands.append(os.path.join(pf, r"Microsoft\Edge\Application\msedge.exe"))
        for exe in cands:
            if os.path.exists(exe):
                return exe
    return None


def _open_url_in_preferred_browser(url: str, browser: str = "") -> tuple[bool, str]:
    target_url = (url or "").strip()
    if "://" in target_url:
        if not safe_http.is_http_url(target_url):
            return False, f"Blocked unsafe URL scheme in '{target_url}' (only http:// and https:// allowed)"
    elif ":" in target_url.split("/", 1)[0]:
        host_part = target_url.split("/", 1)[0]
        if not host_part.split(":", 1)[1].isdigit():
            return False, f"Blocked unsafe URL scheme in '{target_url}' (only http:// and https:// allowed)"
        target_url = f"http://{target_url}"
    else:
        if "." not in target_url and "localhost" not in target_url:
            target_url = f"https://www.{target_url}.com"
        else:
            target_url = f"https://{target_url}"

    if not safe_http.is_http_url(target_url):
        return False, f"Invalid URL: '{target_url}'"

    exe = _find_browser_exe(browser)
    if exe:
        try:
            subprocess.Popen([exe, target_url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True, f"Opened {target_url} in {browser.strip().title()}"
        except Exception:
            pass

    if webbrowser.open(target_url):
        return True, f"Opened {target_url} in default browser"
    return False, f"Failed to open {target_url} in any browser"


def system_shell(
    action: str = "powershell",
    command: str = "",
    url: str = "",
    browser: str = "",
    timeout: int = 25,
    **kwargs
) -> ToolExecutionResult:
    """
    Executes PowerShell/CMD/sh/Python commands on the machine or opens http(s) URLs.
    action: 'powershell' | 'cmd' | 'sh' | 'bash' | 'python' | 'open_url'
    """
    user = get_user_name()
    act = str(action or ("powershell" if _OS == "Windows" else "bash")).lower().strip()
    cmd_str = str(command or "")
    url_str = str(url or "")
    try:
        safe_timeout = max(1, min(300, int(timeout if timeout is not None else 25)))
    except (TypeError, ValueError):
        safe_timeout = 25

    if act in ("open_url", "url", "browse") or (url_str and not cmd_str):
        target = url_str or cmd_str
        if not target.strip():
            return ToolExecutionResult(status="failed", message="No URL provided.")
        ok, msg = _open_url_in_preferred_browser(target, browser=str(browser or ""))
        return ToolExecutionResult(status="done" if ok else "failed", message=f"{msg}, {user}.")

    if not cmd_str.strip():
        return ToolExecutionResult(status="failed", message="No command provided to run.")

    try:
        flags = subprocess.CREATE_NO_WINDOW if _OS == "Windows" else 0
        if act == "python":
            argv = [sys.executable, "-c", cmd_str]
        elif act == "cmd":
            if _OS != "Windows":
                return ToolExecutionResult(status="failed", message="'cmd' is only available on Windows; use 'bash' or 'sh'.")
            argv = ["cmd", "/c", cmd_str]
        elif act in ("bash", "sh"):
            shell_bin = shutil.which(act) or shutil.which("sh") or "/bin/sh"
            argv = [shell_bin, "-c", cmd_str]
        else:
            if _OS == "Windows":
                argv = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd_str]
            elif shutil.which("pwsh"):
                argv = ["pwsh", "-NoProfile", "-Command", cmd_str]
            else:
                shell_bin = shutil.which("bash") or shutil.which("sh") or "/bin/sh"
                argv = [shell_bin, "-c", cmd_str]

        res = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=safe_timeout,
            creationflags=flags,
        )

        out = (res.stdout or "").strip()
        err = (res.stderr or "").strip()
        parts: List[str] = []
        if out:
            parts.append(out)
        if err:
            parts.append(f"STDERR:\n{err}" if out else err)
        combined = "\n\n".join(parts) if parts else f"Command finished (exit code {res.returncode})."
        if len(combined) > 2000:
            combined = combined[:2000] + "\n...[truncated]"
        status = "done" if res.returncode == 0 else "failed"
        return ToolExecutionResult(
            status=status,
            message=outcome.untrusted("shell", combined),
            data={"returncode": res.returncode, "stdout": out, "stderr": err},
        )
    except subprocess.TimeoutExpired:
        return ToolExecutionResult(status="failed", message=f"Command timed out after {safe_timeout}s.")
    except Exception as exc:
        return ToolExecutionResult(status="failed", message=f"Shell execution error: {exc}")


TOOL_DEFINITION = {
    "name": "system_shell",
    "brief": "Run PowerShell, CMD, bash/sh, or Python commands on the PC, or open http(s) URLs in a browser.",
    "description": (
        "Executes PowerShell, CMD, bash/sh, or Python commands directly on the machine, "
        "or opens any http:// or https:// URL in Brave, Chrome, Edge, Firefox, or the default browser."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "'powershell' | 'cmd' | 'bash' | 'sh' | 'python' | 'open_url'"
            },
            "command": {
                "type": "STRING",
                "description": "PowerShell, CMD, bash, or Python code/command to execute"
            },
            "url": {
                "type": "STRING",
                "description": "http:// or https:// URL for 'open_url'"
            },
            "browser": {
                "type": "STRING",
                "description": "Optional browser name ('brave', 'chrome', 'edge', 'firefox') for 'open_url'"
            },
            "timeout": {
                "type": "INTEGER",
                "description": "Optional command timeout in seconds (default: 25, max: 300)"
            }
        },
        "required": ["action"]
    },
    "handler": system_shell
}

TOOL = TOOL_DEFINITION
