"""
JARVIS - AI Optical Hand Gesture & Air-Canvas Workstation Supervisor
Controls the real-time MediaPipe hand tracking, optical mouse navigation, and Air-Canvas overlay.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import os
import platform
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional

import psutil

from config import get_user_name
from core.action_registry import ToolExecutionResult

_GESTURE_LOCK = threading.Lock()
_GESTURE_PROCESS: Optional[subprocess.Popen] = None
_GESTURE_LOG_PATH: Optional[Path] = None
_RUNNER_SCRIPT = Path(__file__).resolve().parent.parent / "gesture_runner.py"
_CNW: dict = (
    {"creationflags": subprocess.CREATE_NO_WINDOW}
    if platform.system() == "Windows" else {}
)


def _matches_gesture_runner(proc: psutil.Process) -> bool:
    """True only if `proc` is actually executing `gesture_runner.py` (never editors/shells/self)."""
    if proc.pid == os.getpid():
        return False
    try:
        cmdline = proc.info.get("cmdline") or []
    except Exception:
        return False
    if not cmdline:
        return False
    # Match argv script element basename strictly (not substring of a file/window argument).
    for arg in cmdline[1:4]:
        try:
            if Path(str(arg)).name.lower() == "gesture_runner.py":
                return True
        except Exception:
            continue
    return False


def _is_gesture_running_unlocked() -> bool:
    global _GESTURE_PROCESS
    if _GESTURE_PROCESS is not None:
        if _GESTURE_PROCESS.poll() is None:
            return True
        _GESTURE_PROCESS = None

    for p in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            if _matches_gesture_runner(p):
                return True
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return False


def _start_gesture_workstation() -> ToolExecutionResult:
    global _GESTURE_PROCESS, _GESTURE_LOG_PATH
    user = get_user_name()
    with _GESTURE_LOCK:
        if _is_gesture_running_unlocked():
            return ToolExecutionResult(
                status="done",
                message=f"The Hand Gesture workstation is already active and tracking optical inputs, {user}.",
            )

        if getattr(sys, "frozen", False):
            cmd = [sys.executable, "--gesture-runner"]
            cwd = str(Path(sys.executable).parent)
        else:
            if not _RUNNER_SCRIPT.exists():
                return ToolExecutionResult(
                    status="failed",
                    message="gesture_runner.py was not found.",
                )
            cmd = [sys.executable, str(_RUNNER_SCRIPT)]
            cwd = str(_RUNNER_SCRIPT.parent)

        stderr_fh = None
        try:
            fd, log_name = tempfile.mkstemp(prefix="jarvis_gesture_", suffix=".log")
            os.close(fd)
            _GESTURE_LOG_PATH = Path(log_name)
            stderr_fh = open(_GESTURE_LOG_PATH, "w", encoding="utf-8", errors="replace")
            kwargs: dict = {
                "cwd": cwd,
                "stdout": subprocess.DEVNULL,
                "stderr": stderr_fh,
                **_CNW,
            }
            if sys.platform != "win32":
                kwargs["start_new_session"] = True
            _GESTURE_PROCESS = subprocess.Popen(cmd, **kwargs)
        except Exception as exc:
            if stderr_fh:
                try:
                    stderr_fh.close()
                except Exception:
                    pass
            return ToolExecutionResult(
                status="failed",
                message=f"Failed to activate hand gesture workstation: {exc}",
            )
        finally:
            if stderr_fh:
                try:
                    stderr_fh.close()
                except Exception:
                    pass

        time.sleep(1.0)
        if _GESTURE_PROCESS.poll() is None:
            return ToolExecutionResult(
                status="done",
                message=f"Hand gesture interface activated, {user}. Optical tracking and air-mouse controls are live.",
            )

        rc = _GESTURE_PROCESS.returncode
        _GESTURE_PROCESS = None
        err_detail = ""
        try:
            if _GESTURE_LOG_PATH and _GESTURE_LOG_PATH.exists():
                err_detail = _GESTURE_LOG_PATH.read_text(encoding="utf-8", errors="replace").strip()[-300:]
        except Exception:
            pass
        if err_detail:
            print(f"[HandGesture] Startup stderr (rc={rc}): {err_detail}")
        return ToolExecutionResult(
            status="failed",
            message=f"The hand gesture process exited unexpectedly (code {rc})"
            + (f": {err_detail}" if err_detail else "."),
        )


def _kill_pid_tree(pid: int) -> None:
    """Terminates a process and its children cross-platform."""
    if not pid or pid == os.getpid():
        return
    try:
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=3,
                **_CNW,
            )
        else:
            try:
                pgid = os.getpgid(pid)
                os.killpg(pgid, signal.SIGTERM)
            except Exception:
                os.kill(pid, signal.SIGTERM)
    except Exception:
        pass


def _stop_gesture_workstation() -> ToolExecutionResult:
    global _GESTURE_PROCESS
    stopped = False
    user = get_user_name()

    with _GESTURE_LOCK:
        if _GESTURE_PROCESS is not None:
            pid = _GESTURE_PROCESS.pid
            try:
                _GESTURE_PROCESS.terminate()
                _GESTURE_PROCESS.wait(timeout=1.5)
                stopped = True
            except Exception:
                try:
                    _GESTURE_PROCESS.kill()
                    stopped = True
                except Exception:
                    pass
            if pid and _GESTURE_PROCESS.poll() is None:
                _kill_pid_tree(pid)
                stopped = True
            _GESTURE_PROCESS = None

        for p in psutil.process_iter(["pid", "name", "cmdline"]):
            try:
                if _matches_gesture_runner(p):
                    pid = p.info["pid"]
                    try:
                        p.terminate()
                        p.wait(timeout=1.0)
                    except Exception:
                        _kill_pid_tree(pid)
                        try:
                            p.kill()
                        except Exception:
                            pass
                    stopped = True
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

    if stopped:
        return ToolExecutionResult(status="done", message=f"Hand gesture workstation closed, {user}.")
    return ToolExecutionResult(status="done", message=f"Hand gesture workstation wasn't running, {user}.")


def hand_gesture(action: str = "activate", **kwargs) -> ToolExecutionResult:
    """
    Supervises the AI Hand Gesture Workstation.
    action: 'activate', 'deactivate', 'toggle', 'status'
    """
    act = str(action or "activate").lower().strip()
    user = get_user_name()

    if act in ("activate", "start", "enable", "on", "run"):
        return _start_gesture_workstation()
    elif act in ("deactivate", "stop", "disable", "off", "close", "kill"):
        return _stop_gesture_workstation()
    elif act in ("toggle", "switch"):
        with _GESTURE_LOCK:
            running = _is_gesture_running_unlocked()
        return _stop_gesture_workstation() if running else _start_gesture_workstation()
    elif act in ("status", "check"):
        with _GESTURE_LOCK:
            running = _is_gesture_running_unlocked()
        st = "ACTIVE and tracking" if running else "STANDBY / INACTIVE"
        return ToolExecutionResult(
            status="done",
            message=f"Hand gesture interface is currently {st}, {user}.",
            data={"active": running},
        )
    return ToolExecutionResult(status="failed", message=f"Unknown hand gesture action: '{action}'")


TOOL_DEFINITION = {
    "name": "hand_gesture",
    "description": "Activates or deactivates the AI Hand Gesture Workstation for webcam hand tracking, air-mouse physics, and air-canvas drawing.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "Action to perform: 'activate', 'deactivate', 'toggle', 'status'"
            }
        },
        "required": ["action"]
    },
    "handler": hand_gesture
}

TOOL = TOOL_DEFINITION
