"""
JARVIS - Total Computer System Governance & Control Engine
Full OS-level authority: Power operations, master volume, display brightness, window state,
media keys, screen capture, trash cleanup, and administrative system utilities.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import ctypes
import platform
import subprocess
from datetime import datetime
from typing import Optional

from config import get_desktop_dir, get_user_name
from core.action_registry import ToolExecutionResult
from core.safety_gate import GLOBAL_SAFETY_GATE
from core.undo_system import GLOBAL_UNDO

_SYS = platform.system()
_CNW: dict = {"creationflags": subprocess.CREATE_NO_WINDOW} if _SYS == "Windows" else {}


def _with_windows_endpoint_volume(fn):
    """Runs `fn(endpoint)` with COM initialized and supports both old and new pycaw."""
    comtypes = None
    inited = False
    try:
        import comtypes as _comtypes
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

        comtypes = _comtypes
        try:
            comtypes.CoInitialize()
            inited = True
        except OSError:
            inited = False

        speakers = AudioUtilities.GetSpeakers()
        endpoint = getattr(speakers, "EndpointVolume", None)
        if endpoint is None:
            dev = getattr(speakers, "_dev", speakers)
            interface = dev.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            endpoint = ctypes.cast(interface, ctypes.POINTER(IAudioEndpointVolume))
        return fn(endpoint)
    finally:
        if inited and comtypes is not None:
            try:
                comtypes.CoUninitialize()
            except Exception:
                pass


def _set_volume_windows(level_percent: int) -> bool:
    """Sets master system volume percentage (0 to 100) using pycaw or PowerShell."""
    if _SYS != "Windows":
        return False
    level = max(0, min(100, int(level_percent)))
    try:
        _with_windows_endpoint_volume(lambda ep: ep.SetMasterVolumeLevelScalar(level / 100.0, None))
        return True
    except Exception:
        # PowerShell fallback (avoids PowerShell's `1..0` counting 1 then 0 when level == 0)
        try:
            steps_up = int(round(level / 2))
            up_part = (
                f"1..{steps_up} | ForEach-Object {{ $obj.SendKeys([char]175) }}"
                if steps_up > 0 else ""
            )
            cmd = (
                "$obj = New-Object -ComObject WScript.Shell; "
                "1..50 | ForEach-Object { $obj.SendKeys([char]174) }; "
                f"{up_part}"
            )
            res = subprocess.run(
                ["powershell", "-NoProfile", "-Command", cmd],
                capture_output=True, timeout=8, **_CNW
            )
            return res.returncode == 0
        except Exception:
            return False


def _get_volume_windows() -> Optional[int]:
    """Reads current master volume percentage, or None on error."""
    if _SYS != "Windows":
        return None
    try:
        scalar = _with_windows_endpoint_volume(lambda ep: ep.GetMasterVolumeLevelScalar())
        return max(0, min(100, int(round(float(scalar) * 100))))
    except Exception:
        return None


def _set_brightness_windows(level_percent: int) -> bool:
    """Sets monitor display brightness on Windows (0 to 100) via WMI PowerShell."""
    if _SYS != "Windows":
        return False
    level = max(0, min(100, int(level_percent)))
    try:
        cmd = f"(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1, {level})"
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", cmd],
            capture_output=True, timeout=8, **_CNW
        )
        return res.returncode == 0
    except Exception:
        return False


def _get_brightness_windows() -> Optional[int]:
    """Gets current monitor brightness percentage, or None on error."""
    if _SYS != "Windows":
        return None
    try:
        cmd = "(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightness).CurrentBrightness"
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", cmd],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=8, **_CNW
        )
        if res.returncode != 0 or not (res.stdout or "").strip():
            return None
        return max(0, min(100, int(res.stdout.strip().splitlines()[-1])))
    except Exception:
        return None


# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================


def computer_control(command: str, value: int = 0, delay_seconds: int = 0) -> ToolExecutionResult:
    """Executes computer hardware, audio, brightness, window, media, and power control."""
    cmd = str(command or "").lower().strip()
    user = get_user_name()

    try:
        val = int(value) if value is not None else 0
    except (TypeError, ValueError):
        return ToolExecutionResult(status="failed", message=f"Invalid numeric value: {value!r}")

    try:
        delay = int(delay_seconds) if delay_seconds is not None else 0
    except (TypeError, ValueError):
        return ToolExecutionResult(status="failed", message=f"Invalid delay_seconds: {delay_seconds!r}")
    if delay < 0:
        return ToolExecutionResult(status="failed", message="delay_seconds cannot be negative.")

    # ── Master Audio Volume ──────────────────────────────────────────────────────
    if cmd == "set_volume":
        if _SYS != "Windows":
            return ToolExecutionResult(status="failed", message="Direct volume control is currently supported on Windows here.")
        target_vol = max(0, min(100, val))
        old_vol = _get_volume_windows()
        if _set_volume_windows(target_vol):
            if old_vol is not None:
                GLOBAL_UNDO.push("volume_change", f"Volume set to {target_vol}%", lambda b=old_vol: _set_volume_windows(b))
            return ToolExecutionResult(status="done", message=f"Master volume set to {target_vol} percent, {user}.", data={"volume": target_vol})
        return ToolExecutionResult(status="failed", message=f"Could not set master volume to {target_vol} percent.")

    elif cmd == "get_volume":
        cur = _get_volume_windows()
        if cur is None:
            return ToolExecutionResult(status="failed", message="Could not read the current master volume.")
        return ToolExecutionResult(status="done", message=f"The current master volume is {cur} percent, {user}.", data={"volume": cur})

    elif cmd == "volume_up":
        cur = _get_volume_windows()
        if cur is None:
            return ToolExecutionResult(status="failed", message="Could not read the current master volume.")
        new_vol = min(100, cur + 10)
        if not _set_volume_windows(new_vol):
            return ToolExecutionResult(status="failed", message="Could not increase master volume.")
        GLOBAL_UNDO.push("volume_change", f"Volume up to {new_vol}%", lambda b=cur: _set_volume_windows(b))
        return ToolExecutionResult(status="done", message=f"Volume increased to {new_vol} percent, {user}.", data={"volume": new_vol})

    elif cmd == "volume_down":
        cur = _get_volume_windows()
        if cur is None:
            return ToolExecutionResult(status="failed", message="Could not read the current master volume.")
        new_vol = max(0, cur - 10)
        if not _set_volume_windows(new_vol):
            return ToolExecutionResult(status="failed", message="Could not decrease master volume.")
        GLOBAL_UNDO.push("volume_change", f"Volume down to {new_vol}%", lambda b=cur: _set_volume_windows(b))
        return ToolExecutionResult(status="done", message=f"Volume decreased to {new_vol} percent, {user}.", data={"volume": new_vol})

    elif cmd in ("mute", "unmute"):
        if _SYS != "Windows":
            return ToolExecutionResult(status="failed", message="Mute/unmute via computer_control is only supported on Windows.")
        try:
            _with_windows_endpoint_volume(lambda ep: ep.SetMute(1 if cmd == "mute" else 0, None))
            state_str = "muted" if cmd == "mute" else "unmuted"
            return ToolExecutionResult(status="done", message=f"System audio {state_str}, {user}.")
        except Exception:
            try:
                ctypes.windll.user32.keybd_event(0xAD, 0, 0, 0)
                ctypes.windll.user32.keybd_event(0xAD, 0, 2, 0)
                return ToolExecutionResult(status="unverified", message="Sent mute toggle key, but could not verify mute state.")
            except Exception as exc:
                return ToolExecutionResult(status="failed", message=f"Could not change mute state: {exc}")

    # ── Display Brightness ───────────────────────────────────────────────────────
    elif cmd == "set_brightness":
        if _SYS != "Windows":
            return ToolExecutionResult(status="failed", message="Brightness control via computer_control is only supported on Windows.")
        target_b = max(0, min(100, val))
        if _set_brightness_windows(target_b):
            return ToolExecutionResult(status="done", message=f"Display brightness adjusted to {target_b} percent, {user}.", data={"brightness": target_b})
        return ToolExecutionResult(status="failed", message=f"Could not set display brightness to {target_b} percent.")

    elif cmd == "get_brightness":
        b = _get_brightness_windows()
        if b is None:
            return ToolExecutionResult(status="failed", message="Could not read screen brightness.")
        return ToolExecutionResult(status="done", message=f"Screen brightness is currently at {b} percent, {user}.", data={"brightness": b})

    # ── Window & Desktop Control ────────────────────────────────────────────────
    elif cmd in ("minimize_all", "show_desktop"):
        if _SYS == "Windows":
            res = subprocess.run(
                ["powershell", "-NoProfile", "-Command", "(New-Object -ComObject Shell.Application).MinimizeAll()"],
                capture_output=True, timeout=8, **_CNW
            )
            if res.returncode == 0:
                return ToolExecutionResult(status="done", message=f"All windows minimized. Showing desktop, {user}.")
            return ToolExecutionResult(status="failed", message="Could not minimize all windows.")
        return ToolExecutionResult(status="failed", message="Minimize all is only supported on Windows here.")

    elif cmd in ("restore_windows", "unminimize_all"):
        if _SYS == "Windows":
            res = subprocess.run(
                ["powershell", "-NoProfile", "-Command", "(New-Object -ComObject Shell.Application).UndoMinimizeALL()"],
                capture_output=True, timeout=8, **_CNW
            )
            if res.returncode == 0:
                return ToolExecutionResult(status="done", message=f"Windows restored to screen, {user}.")
            return ToolExecutionResult(status="failed", message="Could not restore windows.")
        return ToolExecutionResult(status="failed", message="Restore windows is only supported on Windows here.")

    elif cmd == "lock_screen":
        if _SYS == "Windows":
            ok = bool(ctypes.windll.user32.LockWorkStation())
            if ok:
                return ToolExecutionResult(status="done", message=f"Workstation locked, {user}.")
            return ToolExecutionResult(status="failed", message="Windows refused to lock the workstation.")
        return ToolExecutionResult(status="failed", message="Lock screen is only supported on Windows here.")

    elif cmd == "take_screenshot":
        desktop_dir = get_desktop_dir()
        desktop_dir.mkdir(parents=True, exist_ok=True)
        filename = f"Screenshot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        filepath = desktop_dir / filename
        try:
            import mss
            from PIL import Image
            with mss.mss() as sct:
                monitor = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
                sct_img = sct.grab(monitor)
                img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
                img.save(filepath, "PNG")
        except Exception:
            try:
                from PIL import ImageGrab
                img = ImageGrab.grab()
                img.save(filepath, "PNG")
            except Exception as exc:
                return ToolExecutionResult(status="failed", message=f"Screenshot error: {exc}")

        return ToolExecutionResult(
            status="done",
            message=f"Got it {user}, screenshot saved to your Desktop as {filename}.",
            data={"path": str(filepath)},
        )

    elif cmd == "empty_recycle_bin":
        if _SYS != "Windows":
            return ToolExecutionResult(status="failed", message="Empty Recycle Bin is only supported on Windows.")
        try:
            cmd_ps = "Clear-RecycleBin -Force -ErrorAction SilentlyContinue"
            res = subprocess.run(["powershell", "-NoProfile", "-Command", cmd_ps], capture_output=True, timeout=15, **_CNW)
            if res.returncode == 0:
                return ToolExecutionResult(status="done", message=f"Recycle Bin emptied, {user}.")
            return ToolExecutionResult(status="failed", message="Could not empty the Recycle Bin.")
        except Exception as exc:
            return ToolExecutionResult(status="failed", message=f"Could not empty Recycle Bin: {exc}")

    # ── Power Governance ────────────────────────────────────────────────────────
    elif cmd in ("shutdown", "restart", "reboot"):
        action_word = "shutdown" if cmd == "shutdown" else "restart"
        if GLOBAL_SAFETY_GATE.is_confirmation_enabled():
            confirmed = GLOBAL_SAFETY_GATE.request_authorization(
                title=f"Critical Action: System {action_word.title()}",
                details=f"JARVIS is requesting authorization to {action_word} your computer."
            )
            if not confirmed:
                return ToolExecutionResult(status="failed", message=f"System {action_word} aborted.")

        if _SYS != "Windows":
            return ToolExecutionResult(status="failed", message=f"System {action_word} via computer_control is only supported on Windows.")
        flag = "/s" if cmd == "shutdown" else "/r"
        res = subprocess.run(["shutdown", flag, "/t", str(delay)], capture_output=True, timeout=10, **_CNW)
        if res.returncode == 0:
            return ToolExecutionResult(status="done", message=f"System {action_word} scheduled in {delay}s, {user}.")
        return ToolExecutionResult(status="failed", message=f"System {action_word} failed: {(res.stderr or b'').decode('utf-8', 'replace').strip()}")

    elif cmd in ("cancel_shutdown", "abort_shutdown"):
        if _SYS != "Windows":
            return ToolExecutionResult(status="failed", message="Cancel shutdown is only supported on Windows.")
        res = subprocess.run(["shutdown", "/a"], capture_output=True, timeout=10, **_CNW)
        if res.returncode == 0:
            return ToolExecutionResult(status="done", message=f"Scheduled shutdown aborted, {user}.")
        return ToolExecutionResult(status="failed", message="No scheduled shutdown to abort (or access denied).")

    elif cmd in ("sleep", "hibernate"):
        if _SYS == "Windows":
            res = subprocess.run(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"], capture_output=True, timeout=10, **_CNW)
            if res.returncode == 0:
                return ToolExecutionResult(status="done", message=f"System entering sleep state, {user}.")
            return ToolExecutionResult(status="failed", message="Could not put system to sleep.")
        return ToolExecutionResult(status="failed", message="Sleep is only supported on Windows here.")

    elif cmd in ("logoff", "signout"):
        if _SYS != "Windows":
            return ToolExecutionResult(status="failed", message="Logoff is only supported on Windows here.")
        res = subprocess.run(["shutdown", "/l"], capture_output=True, timeout=10, **_CNW)
        if res.returncode == 0:
            return ToolExecutionResult(status="done", message=f"Signing out current user session, {user}.")
        return ToolExecutionResult(status="failed", message="Could not sign out.")

    # ── Media Player Keys ───────────────────────────────────────────────────────
    elif cmd in ("media_play_pause", "media_next", "media_prev"):
        if _SYS != "Windows":
            return ToolExecutionResult(status="failed", message="Media key dispatch here is only supported on Windows.")
        vk_map = {
            "media_play_pause": (0xB3, f"Media playback toggled, {user}."),
            "media_next": (0xB0, f"Track skipped to next, {user}."),
            "media_prev": (0xB1, f"Returning to previous track, {user}."),
        }
        vk, msg = vk_map[cmd]
        ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
        ctypes.windll.user32.keybd_event(vk, 0, 2, 0)
        return ToolExecutionResult(status="done", message=msg)

    return ToolExecutionResult(status="failed", message=f"Unrecognized computer control command: '{command}'")


TOOL_DEFINITION = {
    "name": "computer_control",
    "description": (
        "Controls complete computer hardware, power, audio volume, display brightness, screen lock, "
        "media controls, desktop windows, recycle bin, and screenshots. "
        "Commands: 'shutdown', 'restart', 'cancel_shutdown', 'sleep', 'lock_screen', 'logoff', "
        "'set_volume', 'volume_up', 'volume_down', 'get_volume', 'mute', 'unmute', "
        "'set_brightness', 'get_brightness', 'minimize_all', 'restore_windows', 'take_screenshot', "
        "'empty_recycle_bin', 'media_play_pause', 'media_next', 'media_prev'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "command": {
                "type": "STRING",
                "description": "Command to execute (e.g. 'shutdown', 'set_volume', 'lock_screen', 'minimize_all', 'take_screenshot')"
            },
            "value": {
                "type": "INTEGER",
                "description": "Target percentage level (0-100) when command is 'set_volume' or 'set_brightness'"
            },
            "delay_seconds": {
                "type": "INTEGER",
                "description": "Delay in seconds before shutdown or restart (must be >= 0)"
            }
        },
        "required": ["command"]
    },
    "handler": computer_control
}
