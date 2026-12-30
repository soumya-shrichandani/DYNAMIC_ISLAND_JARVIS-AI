"""
JARVIS - Fast Autonomous Application Launcher & Process Supervisor
Launches desktop applications, Windows settings, browsers, and utilities with multi-tier resolution.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import os
import pathlib
import platform
import re
import shlex
import shutil
import subprocess
import time
from typing import List, Optional, Tuple, Union

import psutil

from config import get_user_name
from core import appidentity
from core.action_registry import ToolExecutionResult

_SYSTEM = platform.system()

_PROTECTED_PROCESS_NAMES = frozenset({
    "svchost.exe",
    "csrss.exe",
    "wininit.exe",
    "lsass.exe",
    "smss.exe",
    "explorer.exe",
    "services.exe",
    "system",
    "system idle process",
    "dwm.exe",
    "winlogon.exe",
    "fontdrvhost.exe",
    "registry",
    "memory compression",
    "init",
    "systemd",
    "launchd",
    "kernel_task",
})


def _resolve_application_path(app_name: str) -> Optional[Union[str, Tuple[str, ...]]]:
    """Resolves an application name to an executable path, argv tuple, .lnk shortcut, or URI scheme."""
    clean = app_name.lower().strip()
    clean = re.sub(r"^(?:the|an|app)\s+", "", clean).strip()
    if not clean:
        return None

    if _SYSTEM == "Windows":
        import winreg

        sys_root = os.environ.get("SystemRoot", r"C:\Windows")
        sys32 = os.path.join(sys_root, "System32")
        pf = os.environ.get("ProgramFiles", "")
        pf86 = os.environ.get("ProgramFiles(x86)", "")
        local_app = os.environ.get("LOCALAPPDATA", "")
        app_data = os.environ.get("APPDATA", "")
        prog_data = os.environ.get("PROGRAMDATA", "")

        # 1. Standard Windows system utilities & URI schemes
        sys_map = {
            "notepad": os.path.join(sys32, "notepad.exe"),
            "calculator": "calc.exe",
            "calc": "calc.exe",
            "cmd": os.path.join(sys32, "cmd.exe"),
            "command prompt": os.path.join(sys32, "cmd.exe"),
            "terminal": "wt.exe",
            "windows terminal": "wt.exe",
            "powershell": os.path.join(sys32, "WindowsPowerShell", "v1.0", "powershell.exe"),
            "explorer": os.path.join(sys_root, "explorer.exe"),
            "file explorer": os.path.join(sys_root, "explorer.exe"),
            "files": os.path.join(sys_root, "explorer.exe"),
            "task manager": os.path.join(sys32, "taskmgr.exe"),
            "taskmgr": os.path.join(sys32, "taskmgr.exe"),
            "paint": os.path.join(sys32, "mspaint.exe"),
            "mspaint": os.path.join(sys32, "mspaint.exe"),
            "control panel": os.path.join(sys32, "control.exe"),
            "settings": "ms-settings:",
            "windows settings": "ms-settings:",
            "snipping tool": os.path.join(sys32, "SnippingTool.exe"),
        }
        if clean in sys_map:
            return sys_map[clean]

        # 2. Browser aliases
        if clean in ("browser", "web browser", "internet", "chrome", "google chrome"):
            browser_candidates = [
                os.path.join(pf, r"Google\Chrome\Application\chrome.exe") if pf else "",
                os.path.join(local_app, r"Google\Chrome\Application\chrome.exe") if local_app else "",
                os.path.join(pf, r"BraveSoftware\Brave-Browser\Application\brave.exe") if pf else "",
                os.path.join(local_app, r"BraveSoftware\Brave-Browser\Application\brave.exe") if local_app else "",
                os.path.join(pf86, r"Microsoft\Edge\Application\msedge.exe") if pf86 else "",
                os.path.join(pf, r"Mozilla Firefox\firefox.exe") if pf else "",
            ]
            for bc in browser_candidates:
                if bc and os.path.exists(bc):
                    return bc

        # 3. Known Office / Developer paths (argv tuples preserve spaces in paths)
        special_map: dict[str, Union[str, Tuple[str, ...]]] = {}
        if local_app:
            vscode_exe = os.path.join(local_app, r"Programs\Microsoft VS Code\Code.exe")
            for k in ("code", "vscode", "vs code", "visual studio code"):
                special_map[k] = vscode_exe
            discord_update = os.path.join(local_app, r"Discord\Update.exe")
            special_map["discord"] = (discord_update, "--processStart", "Discord.exe")
        if app_data:
            special_map["spotify"] = os.path.join(app_data, r"Spotify\Spotify.exe")
        if pf86:
            special_map["steam"] = os.path.join(pf86, r"Steam\steam.exe")
        if pf:
            special_map["excel"] = os.path.join(pf, r"Microsoft Office\Root\Office16\EXCEL.EXE")
            special_map["word"] = os.path.join(pf, r"Microsoft Office\Root\Office16\WINWORD.EXE")
            special_map["powerpoint"] = os.path.join(pf, r"Microsoft Office\Root\Office16\POWERPNT.EXE")

        if clean in special_map:
            entry = special_map[clean]
            exe_check = entry[0] if isinstance(entry, tuple) else entry
            if exe_check and os.path.exists(exe_check):
                return entry

        # 4. Windows Registry App Paths (HKLM & HKCU), exact match before substring
        exact_reg: Optional[str] = None
        partial_reg: Optional[str] = None
        for root_key in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                sub = r"Software\Microsoft\Windows\CurrentVersion\App Paths"
                with winreg.OpenKey(root_key, sub) as key:
                    num_subkeys = winreg.QueryInfoKey(key)[0]
                    for i in range(num_subkeys):
                        kname = winreg.EnumKey(key, i)
                        kname_lower = kname.lower().removesuffix(".exe")
                        if clean != kname_lower and (len(clean) < 3 or clean not in kname_lower):
                            continue
                        try:
                            with winreg.OpenKey(key, kname) as app_key:
                                val = winreg.QueryValue(app_key, None)
                                if not val:
                                    continue
                                expanded = os.path.expandvars(str(val).strip()).strip('"')
                                if os.path.exists(expanded):
                                    if clean == kname_lower:
                                        exact_reg = expanded
                                        break
                                    if partial_reg is None:
                                        partial_reg = expanded
                        except Exception:
                            continue
                if exact_reg:
                    break
            except Exception:
                pass
        if exact_reg or partial_reg:
            return exact_reg or partial_reg

        # 5. Start Menu Shortcuts (.lnk search), exact match first
        shortcut_roots = [
            pathlib.Path(prog_data) / "Microsoft/Windows/Start Menu/Programs" if prog_data else None,
            pathlib.Path(app_data) / "Microsoft/Windows/Start Menu/Programs" if app_data else None,
        ]
        partial_lnk: Optional[str] = None
        for s_root in shortcut_roots:
            if s_root and s_root.exists():
                for lnk in s_root.rglob("*.lnk"):
                    stem_clean = lnk.stem.lower()
                    if clean == stem_clean:
                        return str(lnk)
                    if partial_lnk is None and len(clean) >= 3 and clean in stem_clean:
                        partial_lnk = str(lnk)
        if partial_lnk:
            return partial_lnk

    elif _SYSTEM == "Darwin":
        mac_app = appidentity.launcher_name(clean)
        for cand in (mac_app, app_name.strip()):
            for base in (pathlib.Path("/Applications"), pathlib.Path.home() / "Applications"):
                bundle = base / f"{cand}.app"
                if bundle.exists():
                    return str(bundle)

    # 6. Global PATH lookup
    binary_on_path = shutil.which(clean) or (shutil.which(f"{clean}.exe") if _SYSTEM == "Windows" else None)
    if binary_on_path:
        return binary_on_path

    return None


def _is_protected_process(proc: psutil.Process, self_pids: set[int], own_exes: set[str]) -> bool:
    """True if `proc` is the OS, critical system daemon, or part of JARVIS itself."""
    pid = proc.pid
    if pid in self_pids or pid == os.getpid() or pid <= 4:
        return True
    try:
        name = (proc.info.get("name") or "").lower().strip()
        if name in _PROTECTED_PROCESS_NAMES:
            return True
        exe = proc.info.get("exe")
        if exe and os.path.normcase(exe) in own_exes:
            return True
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return True
    return False


def _find_running_process(target_name: str) -> Tuple[List[psutil.Process], int]:
    """
    Finds matching non-protected running processes ranked exact-first.
    Returns (matches, skipped_protected_count).
    """
    target_lower = target_name.lower().removesuffix(".exe").replace(" ", "")
    if len(target_lower) < 2:
        return [], 0

    alias_map = {
        "calculator": ["calculatorapp", "calc"],
        "calc": ["calculatorapp", "calc"],
        "vscode": ["code"],
        "visualstudiocode": ["code"],
        "word": ["winword"],
        "microsoftword": ["winword"],
        "powerpoint": ["powerpnt"],
        "edge": ["msedge"],
        "microsoftedge": ["msedge"],
        "googlechrome": ["chrome"],
        "terminal": ["windowsterminal", "wt"],
        "windowsterminal": ["windowsterminal", "wt"],
        "paint": ["mspaint"],
        "taskmanager": ["taskmgr"],
        "fileexplorer": ["explorer"],
    }
    candidates = alias_map.get(target_lower, [target_lower])
    self_pids = appidentity.own_pids()
    own_exes = appidentity.self_exes()

    exact_matches: List[psutil.Process] = []
    partial_matches: List[psutil.Process] = []
    skipped_protected = 0

    for proc in psutil.process_iter(["pid", "name", "exe"]):
        try:
            raw_name = (proc.info.get("name") or "").lower().removesuffix(".exe").replace(" ", "")
            if not raw_name:
                continue
            is_exact = any(c == raw_name for c in candidates)
            is_partial = (not is_exact) and any(len(c) >= 4 and c in raw_name for c in candidates)
            if not (is_exact or is_partial):
                continue
            if _is_protected_process(proc, self_pids, own_exes):
                skipped_protected += 1
                continue
            if is_exact:
                exact_matches.append(proc)
            else:
                partial_matches.append(proc)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    return (exact_matches if exact_matches else partial_matches), skipped_protected


def _focus_window_windows(target_name: str) -> bool:
    """Attempts to bring an existing window to the foreground on Windows."""
    try:
        import win32gui
        import win32con

        found_hwnd = None
        target_lower = target_name.lower()

        def enum_cb(hwnd, _):
            nonlocal found_hwnd
            if win32gui.IsWindowVisible(hwnd):
                title = win32gui.GetWindowText(hwnd).lower()
                if target_lower in title and not found_hwnd:
                    found_hwnd = hwnd

        win32gui.EnumWindows(enum_cb, None)
        if found_hwnd:
            win32gui.ShowWindow(found_hwnd, win32con.SW_RESTORE)
            win32gui.SetForegroundWindow(found_hwnd)
            return True
    except Exception:
        pass
    return False


def _desktop_search_fallback(app_name: str) -> bool:
    """Types a sanitized app name into Windows Start Menu search as the last-resort fallback."""
    if _SYSTEM != "Windows":
        return False
    safe_name = re.sub(r"[\x00-\x1f\x7f]+", " ", str(app_name or "")).strip()[:60]
    if not safe_name:
        return False
    try:
        import pyautogui
        pyautogui.FAILSAFE = True
        pyautogui.press("win")
        time.sleep(0.4)
        pyautogui.write(safe_name, interval=0.03)
        time.sleep(0.4)
        pyautogui.press("enter")
        return True
    except Exception:
        return False


def _launch_resolved(resolved: Union[str, Tuple[str, ...]]) -> bool:
    """Launches a resolved executable, argv tuple, shortcut, or URI cleanly."""
    try:
        if isinstance(resolved, tuple):
            subprocess.Popen(list(resolved), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        if _SYSTEM == "Windows":
            if resolved.endswith(".lnk") or re.match(r"^[a-zA-Z][a-zA-Z0-9+\-.]*:$", resolved):
                os.startfile(resolved)
                return True
            if os.path.exists(resolved):
                os.startfile(resolved)
                return True
            subprocess.Popen(shlex.split(resolved, posix=False), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        if _SYSTEM == "Darwin":
            if resolved.endswith(".app"):
                subprocess.Popen(["open", resolved], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                subprocess.Popen([resolved], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        subprocess.Popen([resolved], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except Exception:
        return False


# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================


def app_launcher(action: str, app_name: str = "") -> ToolExecutionResult:
    """
    Launches, focuses, or terminates an application.
    action: 'open', 'close', 'kill', 'list_running'
    app_name: Name of the application (optional when action is 'list_running')
    """
    act = str(action or "").lower().strip()
    raw_name = str(app_name or "").strip()
    target = raw_name.lower()
    user = get_user_name()

    if act == "list_running":
        top_apps: List[str] = []
        skip_names = _PROTECTED_PROCESS_NAMES | {"conhost.exe"}
        for p in psutil.process_iter(["name"]):
            try:
                name = str(p.info.get("name") or "").strip()
                if not name:
                    continue
                low = name.lower()
                if low in skip_names:
                    continue
                if _SYSTEM == "Windows" and not low.endswith(".exe"):
                    continue
                display = name[:-4] if low.endswith(".exe") else name
                top_apps.append(display)
            except Exception:
                continue
        unique_apps = sorted(set(top_apps))[:20]
        return ToolExecutionResult(
            status="done",
            message=f"Active user applications include: {', '.join(unique_apps)}",
            data={"running": unique_apps},
        )

    if not target:
        return ToolExecutionResult(status="failed", message=f"Please tell me which app to {act}, {user}.")

    if act in ("open", "launch", "start", "run"):
        if _SYSTEM == "Windows" and _focus_window_windows(target):
            return ToolExecutionResult(
                status="done",
                message=f"Brought {raw_name} to the front for you, {user}.",
            )

        resolved = _resolve_application_path(target)
        if resolved and _launch_resolved(resolved):
            time.sleep(0.3)
            head = resolved[0] if isinstance(resolved, tuple) else resolved
            display_name = pathlib.Path(head).stem if head and not head.endswith(":") else raw_name
            return ToolExecutionResult(
                status="done",
                message=f"Opened {display_name}, {user}.",
            )

        if _desktop_search_fallback(raw_name):
            return ToolExecutionResult(
                status="unverified",
                message=f"I typed '{raw_name}' into Start search, {user}, but couldn't confirm it launched.",
            )

        return ToolExecutionResult(
            status="failed",
            message=f"I couldn't find or open '{raw_name}', {user}.",
        )

    if act in ("close", "quit", "terminate", "kill"):
        if len(target.removesuffix(".exe").replace(" ", "")) < 2:
            return ToolExecutionResult(
                status="failed",
                message=f"'{raw_name}' is too short to safely match a running app, {user}.",
            )

        procs, skipped_protected = _find_running_process(target)
        if not procs:
            if skipped_protected:
                return ToolExecutionResult(
                    status="failed",
                    message=f"Refused to close '{raw_name}' — it is a protected system or JARVIS process, {user}.",
                )
            return ToolExecutionResult(
                status="done",
                message=f"'{raw_name}' isn't running right now, {user}.",
            )

        closed_count = 0
        if act != "kill" and _SYSTEM == "Windows":
            for p in procs:
                try:
                    appidentity._post_close_windows(p.pid)
                except Exception:
                    pass
            deadline = time.monotonic() + 1.5
            remaining: List[psutil.Process] = []
            for p in procs:
                try:
                    while time.monotonic() < deadline and p.is_running() and p.status() != psutil.STATUS_ZOMBIE:
                        time.sleep(0.1)
                    if not p.is_running() or p.status() == psutil.STATUS_ZOMBIE:
                        closed_count += 1
                    else:
                        remaining.append(p)
                except psutil.NoSuchProcess:
                    closed_count += 1
                except Exception:
                    remaining.append(p)
            procs = remaining

        for p in procs:
            try:
                if act == "kill":
                    p.kill()
                else:
                    p.terminate()
                closed_count += 1
            except psutil.NoSuchProcess:
                closed_count += 1
            except Exception:
                continue

        if closed_count == 0:
            return ToolExecutionResult(
                status="failed",
                message=f"Couldn't close '{raw_name}' (access denied or still running), {user}.",
            )
        return ToolExecutionResult(
            status="done",
            message=f"Closed {raw_name} ({closed_count} process{'es' if closed_count != 1 else ''}), {user}.",
        )

    return ToolExecutionResult(status="failed", message=f"Unknown app action: '{action}'")


TOOL_DEFINITION = {
    "name": "app_launcher",
    "description": "Opens, focuses, or terminates applications and checks running processes. Supports 'open', 'close', 'kill', 'list_running'.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "Action to perform: 'open', 'close', 'kill', 'list_running'"
            },
            "app_name": {
                "type": "STRING",
                "description": "Application name or alias (e.g. 'chrome', 'vscode', 'notepad', 'calculator', 'settings'). Optional for 'list_running'."
            }
        },
        "required": ["action"]
    },
    "handler": app_launcher
}
