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

        # Clear any stale IPC descriptor left behind by a prior hard crash/kill.
        try:
            from gesture_v3.ipc import IPC_INFO_FILE
            IPC_INFO_FILE.unlink(missing_ok=True)
        except Exception:
            pass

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


def _ensure_canvas_ready() -> tuple[bool, str]:
    """Starts the Hand Gesture workstation if needed, waits for IPC, and opens Canvas Overlay."""
    from gesture_v3.ipc import send_gesture_command, wait_for_gesture_ipc

    with _GESTURE_LOCK:
        running = _is_gesture_running_unlocked()
    if not running:
        start_res = _start_gesture_workstation()
        if start_res.status == "failed":
            return False, start_res.message

    if not wait_for_gesture_ipc(timeout_s=7.5):
        return False, "Gesture workstation started, but the canvas IPC bridge did not come online in time."

    resp = send_gesture_command("set_mode", {"mode": "drawing"}, timeout=2.5)
    if not resp.get("ok"):
        return False, f"Could not switch to Canvas Overlay: {resp.get('error', 'unknown error')}"
    return True, "ready"


def hand_gesture(
    action: str = "activate",
    drawing: str = "",
    color: str = "",
    **kwargs,
) -> ToolExecutionResult:
    """
    Supervises the AI Hand Gesture Workstation and voice-driven Air-Canvas drawing.
    action: 'activate', 'deactivate', 'toggle', 'status', 'canvas', 'mouse', 'draw', 'clear', 'save', 'color'
    """
    from actions.canvas_draw import get_strokes_for_prompt, resolve_color
    from gesture_v3.ipc import send_gesture_command, wait_for_gesture_ipc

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
        ipc_state = send_gesture_command("ping", timeout=0.6) if running else {}
        mode_str = str(ipc_state.get("mode") or "unknown").upper() if ipc_state.get("ok") else ""
        st = f"ACTIVE ({mode_str} mode)" if mode_str else ("ACTIVE and tracking" if running else "STANDBY / INACTIVE")
        return ToolExecutionResult(
            status="done",
            message=f"Hand gesture interface is currently {st}, {user}.",
            data={"active": running, "mode": mode_str.lower() if mode_str else None},
        )
    elif act in ("canvas", "draw_mode", "open_canvas", "overlay"):
        ok, err = _ensure_canvas_ready()
        if not ok:
            return ToolExecutionResult(status="failed", message=err)
        if color:
            hex_col = resolve_color(color)
            send_gesture_command("set_color", {"color": hex_col, "label": color.upper()})
        return ToolExecutionResult(
            status="done",
            message=f"Hand gesture Canvas Overlay is live, {user}. Raise 1 finger to draw, 2 to hover, 3 to erase, or tell me what to sketch.",
            data={"mode": "drawing"},
        )
    elif act in ("mouse", "mouse_mode"):
        with _GESTURE_LOCK:
            running = _is_gesture_running_unlocked()
        if not running:
            res = _start_gesture_workstation()
            return res
        if not wait_for_gesture_ipc(timeout_s=4.0):
            return ToolExecutionResult(status="failed", message="Gesture workstation IPC is unavailable.")
        resp = send_gesture_command("set_mode", {"mode": "mouse"}, timeout=2.0)
        if not resp.get("ok"):
            return ToolExecutionResult(status="failed", message=f"Failed switching to mouse mode: {resp.get('error')}")
        return ToolExecutionResult(status="done", message=f"Switched hand gesture workstation back to Air-Mouse mode, {user}.", data={"mode": "mouse"})
    elif act in ("draw", "sketch", "paint"):
        prompt = str(drawing or kwargs.get("prompt") or kwargs.get("shape") or "").strip()
        if not prompt:
            return ToolExecutionResult(status="failed", message="Tell me what to draw on the canvas (e.g., a star, benzene ring, house, or rocket).")
        hex_col = resolve_color(color) if color else "#00FFFF"
        strokes, source_label, gen_err = get_strokes_for_prompt(prompt, color=hex_col)
        if not strokes:
            return ToolExecutionResult(status="failed", message=gen_err or f"Couldn't generate strokes for '{prompt}'.")
        ok, err = _ensure_canvas_ready()
        if not ok:
            return ToolExecutionResult(status="failed", message=err)
        resp = send_gesture_command(
            "draw_strokes",
            {"strokes": strokes, "animate": True, "label": prompt[:32]},
            timeout=3.5,
        )
        if not resp.get("ok"):
            return ToolExecutionResult(status="failed", message=f"Canvas refused draw command: {resp.get('error', 'unknown')}")
        return ToolExecutionResult(
            status="done",
            message=f"Drawing '{prompt}' on the hand-gesture canvas ({source_label}, {len(strokes)} strokes). You can keep drawing or erase with your hand right over it!",
            data={"drawing": prompt, "strokes": len(strokes), "source": source_label},
        )
    elif act in ("clear", "clear_canvas", "erase_all"):
        with _GESTURE_LOCK:
            running = _is_gesture_running_unlocked()
        if not running:
            return ToolExecutionResult(status="done", message="Hand gesture canvas isn't open right now.")
        resp = send_gesture_command("clear_canvas", timeout=2.0)
        if not resp.get("ok"):
            return ToolExecutionResult(status="failed", message=f"Couldn't clear canvas: {resp.get('error')}")
        return ToolExecutionResult(status="done", message=f"Canvas cleared, {user}.")
    elif act in ("save", "save_canvas", "screenshot_canvas"):
        with _GESTURE_LOCK:
            running = _is_gesture_running_unlocked()
        if not running:
            return ToolExecutionResult(status="failed", message="Hand gesture canvas isn't running.")
        resp = send_gesture_command("save_canvas", timeout=2.5)
        if not resp.get("ok"):
            return ToolExecutionResult(status="failed", message=f"Couldn't save canvas: {resp.get('error')}")
        return ToolExecutionResult(status="done", message=f"Saved your canvas snapshot to the drawings folder, {user}.")
    elif act in ("color", "set_color"):
        if not color and not drawing:
            return ToolExecutionResult(status="failed", message="Specify a color name or hex code (e.g., cyan, red, gold, green, purple).")
        picked = color or drawing
        hex_col = resolve_color(picked)
        ok, err = _ensure_canvas_ready()
        if not ok:
            return ToolExecutionResult(status="failed", message=err)
        resp = send_gesture_command("set_color", {"color": hex_col, "label": picked.upper()}, timeout=2.0)
        if not resp.get("ok"):
            return ToolExecutionResult(status="failed", message=f"Couldn't change color: {resp.get('error')}")
        return ToolExecutionResult(status="done", message=f"Canvas brush color set to {picked} ({hex_col}), {user}.")

    return ToolExecutionResult(status="failed", message=f"Unknown hand gesture action: '{action}'")


TOOL_DEFINITION = {
    "name": "hand_gesture",
    "description": (
        "Controls the AI Hand Gesture Workstation: activate/deactivate webcam tracking, switch between Air-Mouse "
        "and transparent Canvas Overlay modes, draw vector shapes or AI sketches live onto the canvas via voice, "
        "change brush color, clear, or save artwork."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "Action: 'activate', 'deactivate', 'toggle', 'status', 'canvas', 'mouse', 'draw', 'clear', 'save', 'color'"
            },
            "drawing": {
                "type": "STRING",
                "description": "For action='draw': what to sketch on the canvas (e.g. 'star', 'heart', 'benzene ring', 'house', 'rocket', 'cat')."
            },
            "color": {
                "type": "STRING",
                "description": "Optional brush color name or hex (e.g. 'cyan', 'red', 'gold', 'green', 'purple', '#00FFFF')."
            },
        },
        "required": ["action"]
    },
    "handler": hand_gesture
}

TOOL = TOOL_DEFINITION
