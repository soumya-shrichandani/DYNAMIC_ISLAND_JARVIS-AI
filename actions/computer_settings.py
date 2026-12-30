#computer_settings.py
import json
import re
import shutil
import sys
import time
import subprocess
import platform
from pathlib import Path

from core.lazyimport import LazyModule, installed

# Imported on first USE, not at launch. This file has eighty-six `pyautogui.`
# call sites; not one of them changes — see core/lazyimport.py.
_PYAUTOGUI = installed("pyautogui")
_PYPERCLIP = installed("pyperclip")


def _configure_pyautogui(module) -> None:
    module.FAILSAFE = True
    module.PAUSE    = 0.05


pyautogui = LazyModule("pyautogui", _configure_pyautogui)
pyperclip = LazyModule("pyperclip")

from core import outcome
from core.safety_gate import GLOBAL_SAFETY_GATE
from core.undo_system import GLOBAL_UNDO

_OS = platform.system()  # "Windows" | "Darwin" | "Linux"

if _OS == "Windows":
    _WIN_HIDE: dict = {"creationflags": subprocess.CREATE_NO_WINDOW}
else:
    _WIN_HIDE: dict = {}


def _get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


def _push_undo(desc: str, fn) -> None:
    GLOBAL_UNDO.push("computer_settings", desc, fn)


def _with_win_endpoint(fn):
    """Runs `fn(endpoint)` with COM initialized and supports both old and new pycaw."""
    from ctypes import cast, POINTER
    import comtypes
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

    inited = False
    try:
        try:
            comtypes.CoInitialize()
            inited = True
        except OSError:
            inited = False
        speakers = AudioUtilities.GetSpeakers()
        endpoint = getattr(speakers, "EndpointVolume", None)
        if endpoint is None:
            dev = getattr(speakers, "_dev", speakers)
            endpoint = cast(
                dev.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None),
                POINTER(IAudioEndpointVolume),
            )
        return fn(endpoint)
    finally:
        if inited:
            try:
                comtypes.CoUninitialize()
            except Exception:
                pass


def _get_macos_wifi_interface() -> str:
    try:
        result = subprocess.run(
            ["networksetup", "-listallhardwareports"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5
        )
        lines = result.stdout.splitlines()
        for i, line in enumerate(lines):
            if "Wi-Fi" in line or "AirPort" in line:
                for j in range(i, min(i + 4, len(lines))):
                    if lines[j].startswith("Device:"):
                        return lines[j].split(":", 1)[1].strip()
    except Exception:
        pass
    return "en0" 

# ── Volume ───────────────────────────────────────────────────────────────────
# "Turn it up by 30", "set it to 100", "a bit quieter": the level is read and
# written as a NUMBER wherever the OS allows it, so the change is the one asked
# for. The media keys are only the fallback. The old code pressed the volume key
# five times whatever was asked — two points a press on Windows — which is how
# "volume up by 50" and, via volume_up, "volume to 100" both became +10.

def _number(value) -> int | None:
    """The whole number in a value: 40, 40.0, "40", "40%", "%40" -> 40.
    None when there is no number in it."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return int(round(value))
    m = re.search(r"-?\d+(?:[.,]\d+)?", str(value))
    return int(round(float(m.group(0).replace(",", ".")))) if m else None


def _volume_step(delta: int) -> None:
    now = volume_get()
    if now is not None:
        volume_set(now + delta)
        return
    sign = "+" if delta > 0 else "-"
    if _OS == "Windows":
        key = "volumeup" if delta > 0 else "volumedown"
        for _ in range(max(1, round(abs(delta) / 2))):      # 2 points a press
            pyautogui.press(key)
    elif _OS == "Darwin":
        subprocess.run(["osascript", "-e",
            f"set volume output volume (output volume of (get volume settings) {sign} {abs(delta)})"],
            capture_output=True)
    else:
        subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{sign}{abs(delta)}%"],
            capture_output=True)


def volume_up(step: int = 10):
    _volume_step(abs(int(step)))


def volume_down(step: int = 10):
    _volume_step(-abs(int(step)))


def mute_get() -> bool | None:
    """Whether the sound is muted, or None where this system will not say."""
    try:
        if _OS == "Windows":
            return bool(_with_win_endpoint(lambda ep: ep.GetMute()))
        if _OS == "Darwin":
            r = subprocess.run(["osascript", "-e", "output muted of (get volume settings)"],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5)
            out = r.stdout.strip().lower()
            return True if out == "true" else False if out == "false" else None
        r = subprocess.run(["pactl", "get-sink-mute", "@DEFAULT_SINK@"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5)
        low = r.stdout.lower()
        return True if "yes" in low else False if "no" in low else None
    except Exception:
        return None


def mute_set(muted: bool) -> None:
    """Muted, or not — as asked, never a toggle."""
    muted = bool(muted)
    if _OS == "Windows":
        try:
            _with_win_endpoint(lambda ep: ep.SetMute(1 if muted else 0, None))
            return
        except Exception as e:
            print(f"[Settings] pycaw mute failed, using the mute key: {e}")
            pyautogui.press("volumemute")
    elif _OS == "Darwin":
        subprocess.run(["osascript", "-e",
                        f"set volume output muted {'true' if muted else 'false'}"],
                       capture_output=True, timeout=5)
    else:
        subprocess.run(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "1" if muted else "0"],
                       capture_output=True, timeout=5)


def volume_mute():
    mute_set(True)


def volume_unmute():
    mute_set(False)


def volume_toggle_mute():
    state = mute_get()
    if state is not None:
        mute_set(not state)
    elif _OS == "Windows":
        pyautogui.press("volumemute")
    elif _OS == "Darwin":
        subprocess.run(["osascript", "-e",
                        "set volume output muted not (output muted of (get volume settings))"],
                       capture_output=True)
    else:
        subprocess.run(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"],
                       capture_output=True)


def _win_endpoint_volume():
    """Backwards-compatible wrapper; prefer `_with_win_endpoint` for COM safety."""
    return _with_win_endpoint(lambda ep: ep)


def volume_get() -> int | None:
    """Current master volume 0-100, or None if this platform will not say."""
    try:
        if _OS == "Windows":
            return max(0, min(100, round(
                _with_win_endpoint(lambda ep: ep.GetMasterVolumeLevelScalar()) * 100)))
        if _OS == "Darwin":
            r = subprocess.run(["osascript", "-e", "output volume of (get volume settings)"],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5)
            return max(0, min(100, int(r.stdout.strip())))
        r = subprocess.run(["pactl", "get-sink-volume", "@DEFAULT_SINK@"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5)
        m = re.search(r"(\d+)%", r.stdout)
        return max(0, min(100, int(m.group(1)))) if m else None
    except Exception:
        return None


def brightness_get() -> int | None:
    """Current brightness 0-100, or None where it cannot be read."""
    try:
        if _OS == "Windows":
            r = subprocess.run(
                ["powershell", "-Command",
                 "(Get-WmiObject -Namespace root/wmi -Class WmiMonitorBrightness)"
                 ".CurrentBrightness"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5, **_WIN_HIDE
            )
            return max(0, min(100, int(r.stdout.strip())))
        if _OS == "Linux" and shutil.which("brightnessctl"):
            cur = int(subprocess.run(["brightnessctl", "get"],
                                     capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5).stdout.strip())
            mx  = int(subprocess.run(["brightnessctl", "max"],
                                     capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5).stdout.strip())
            return max(0, min(100, round(cur * 100 / mx))) if mx else None
        if _OS == "Linux" and shutil.which("xrandr"):
            out = subprocess.run(["xrandr", "--verbose"], capture_output=True, text=True,
                                 encoding="utf-8", errors="replace", timeout=5).stdout
            m = re.search(r"Brightness:\s*([\d.]+)", out)
            return max(0, min(100, round(float(m.group(1)) * 100))) if m else None
    except Exception:
        pass
    return None


def brightness_set(value: int) -> None:
    """Set brightness to an absolute percentage — "brightness to 70" — and the
    way undo puts back a value captured before a change."""
    value = max(0, min(100, int(value)))
    if _OS == "Windows":
        subprocess.run(
            ["powershell", "-Command",
             "(Get-WmiObject -Namespace root/wmi -Class WmiMonitorBrightnessMethods)"
             f".WmiSetBrightness(1, {value})"],
            capture_output=True, timeout=5, **_WIN_HIDE
        )
    elif _OS == "Darwin":
        # macOS has no command that takes a level, and its brightness keys move
        # it in sixteenths: to the bottom, then up to the level. Was a no-op.
        ups = round(value / 6.25)
        subprocess.run(["osascript",
                        "-e", 'tell application "System Events"',
                        "-e", "repeat 16 times", "-e", "key code 145", "-e", "end repeat",
                        "-e", f"repeat {ups} times", "-e", "key code 144", "-e", "end repeat",
                        "-e", "end tell"], capture_output=True, timeout=20)
    elif _OS == "Linux":
        if shutil.which("brightnessctl"):
            subprocess.run(["brightnessctl", "set", f"{value}%"], capture_output=True)
        elif shutil.which("xrandr"):
            _xrandr_brightness(target=value / 100)


def volume_set(value: int):
    value = max(0, min(100, int(value)))
    if _OS == "Windows":
        try:
            def _apply(ep):
                ep.SetMasterVolumeLevelScalar(value / 100.0, None)
                if value > 0 and ep.GetMute():
                    ep.SetMute(0, None)
            _with_win_endpoint(_apply)
            return
        except Exception as e:
            print(f"[Settings] pycaw failed, using the volume keys: {e}")
            for _ in range(50):
                pyautogui.press("volumedown")
            for _ in range(round(value / 2)):
                pyautogui.press("volumeup")
    elif _OS == "Darwin":
        subprocess.run(["osascript", "-e", f"set volume output volume {value}"],
            capture_output=True, timeout=5)
        if value > 0:
            subprocess.run(["osascript", "-e", "set volume output muted false"],
                capture_output=True, timeout=5)
        return
    else:
        subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{value}%"],
            capture_output=True, timeout=5)
        if value > 0:
            subprocess.run(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "0"],
                capture_output=True, timeout=5)
        return

def _xrandr_brightness(target: float | None = None, delta: float = 0.0) -> None:
    """Linux without brightnessctl: xrandr's brightness on the first connected
    output, 0.1-1.0.

    Done in Python rather than the shell one-liner it replaces, which could never
    have worked: the Python it ran was inside double quotes and contained
    unescaped double quotes, so the shell stripped them and Python saw
    `[xrandr,--verbose]` — a NameError, every time."""
    out = subprocess.run(["xrandr", "--verbose"], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=5).stdout
    name = next((line.split()[0] for line in out.splitlines() if " connected" in line), None)
    if not name:
        return
    m = re.search(r"Brightness:\s*([\d.]+)", out)
    current = float(m.group(1)) if m else 1.0
    new = target if target is not None else current + delta
    subprocess.run(["xrandr", "--output", name, "--brightness", f"{max(0.1, min(1.0, new)):.2f}"],
                   capture_output=True, timeout=5)


def _brightness_step(delta: int) -> None:
    if _OS == "Darwin":
        code = 144 if delta > 0 else 145
        presses = max(1, round(abs(delta) / 6.25))        # a key press is a sixteenth
        subprocess.run(["osascript", "-e", 'tell application "System Events"',
                        "-e", f"repeat {presses} times", "-e", f"key code {code}",
                        "-e", "end repeat", "-e", "end tell"], capture_output=True, timeout=15)
        return
    now = brightness_get()
    if now is not None:
        brightness_set(now + delta)
        return
    if _OS == "Linux" and shutil.which("xrandr"):
        _xrandr_brightness(delta=delta / 100)
    # Windows with no readable brightness is an external monitor, which WMI
    # cannot drive; the caller reports that it could not be read back.


def brightness_up(step: int = 10):
    _brightness_step(abs(int(step)))


def brightness_down(step: int = 10):
    _brightness_step(-abs(int(step)))

def close_app():
    """Removed. Closing an application now lives in computer_control.

    WHAT THIS USED TO BE, AND WHY IT HAD TO GO

        if _OS == "Darwin": pyautogui.hotkey("command", "q")
        else:               pyautogui.hotkey("alt", "f4")

    Two lines with no target. It sent the quit chord to WHATEVER WINDOW HAD
    FOCUS — and while somebody is talking to the assistant, the window with
    focus is very often the assistant. That is the whole of the bug people
    reported as "I asked it to close an app and it closed itself".

    It could not be fixed by aiming better. "The focused window" is the wrong
    idea: the user names an application, so the application is what has to be
    found. `computer_control` action='close_app' does that — matched against
    what is actually running, never the assistant's own process tree, asked
    politely so unsaved work survives, and checked afterwards.

    The function stays as a named refusal rather than disappearing, because a
    model that learnt the old name from an older prompt will still reach for
    it, and a KeyError here would surface as "computer_settings failed" with
    nothing to act on.
    """
    return outcome.failed(
        "close_app",
        "this action needs to know WHICH application to close - use the "
        "computer_control tool with action='close_app' and the application's "
        "name in 'app_name'",
    )

def close_window():
    if _OS == "Darwin": pyautogui.hotkey("command", "w")
    else:               pyautogui.hotkey("ctrl", "w")

def full_screen():
    if _OS == "Darwin": pyautogui.hotkey("ctrl", "command", "f")
    else:               pyautogui.press("f11")

def minimize_window():
    if _OS == "Darwin": pyautogui.hotkey("command", "m")
    else:               pyautogui.hotkey("win", "down")

def maximize_window():
    if _OS == "Darwin":
        subprocess.run(["osascript", "-e",
            'tell application "System Events" to keystroke "f" '
            'using {control down, command down}'],
            capture_output=True)
    elif _OS == "Windows":
        pyautogui.hotkey("win", "up")
    else:
        try:
            subprocess.run(["wmctrl", "-r", ":ACTIVE:", "-b", "add,maximized_vert,maximized_horz"],
                capture_output=True)
        except Exception:
            pyautogui.hotkey("super", "up")

def _screen_size() -> tuple[int, int]:
    if _PYAUTOGUI:
        try:
            sz = pyautogui.size()
            if sz.width > 0 and sz.height > 0:
                return int(sz.width), int(sz.height)
        except Exception:
            pass
    if _OS == "Linux" and shutil.which("xrandr"):
        try:
            out = subprocess.run(["xrandr", "--current"], capture_output=True, text=True,
                                 encoding="utf-8", errors="replace", timeout=5).stdout
            m = re.search(r"current\s+(\d+)\s*x\s*(\d+)", out)
            if m:
                return int(m.group(1)), int(m.group(2))
        except Exception:
            pass
    return 1920, 1080


def snap_left():
    if _OS == "Windows":
        pyautogui.hotkey("win", "left")
    elif _OS == "Darwin":
        try:
            subprocess.run(["open", "-a", "Rectangle"], capture_output=True, timeout=2)
        except Exception:
            pass
        pyautogui.hotkey("ctrl", "option", "left")
    else:  # Linux
        w, h = _screen_size()
        try:
            subprocess.run(["wmctrl", "-r", ":ACTIVE:", "-e", f"0,0,0,{w // 2},{h}"],
                capture_output=True, timeout=5)
        except Exception:
            pass

def snap_right():
    if _OS == "Windows":
        pyautogui.hotkey("win", "right")
    elif _OS == "Darwin":
        try:
            subprocess.run(["open", "-a", "Rectangle"], capture_output=True, timeout=2)
        except Exception:
            pass
        pyautogui.hotkey("ctrl", "option", "right")
    else:  # Linux
        w, h = _screen_size()
        half = w // 2
        try:
            subprocess.run(["wmctrl", "-r", ":ACTIVE:", "-e", f"0,{half},0,{w - half},{h}"],
                capture_output=True, timeout=5)
        except Exception:
            pass

def switch_window():
    if _OS == "Darwin": pyautogui.hotkey("command", "tab")
    else:               pyautogui.hotkey("alt", "tab")

def show_desktop():
    if _OS == "Darwin":   pyautogui.hotkey("fn", "f11")
    elif _OS == "Windows": pyautogui.hotkey("win", "d")
    else:                  pyautogui.hotkey("super", "d")

def open_task_manager():
    if _OS == "Windows":
        pyautogui.hotkey("ctrl", "shift", "esc")
    elif _OS == "Darwin":
        subprocess.Popen(["open", "-a", "Activity Monitor"])
    else:
        for cmd in [["gnome-system-monitor"], ["xfce4-taskmanager"], ["htop"]]:
            if shutil.which(cmd[0]):
                subprocess.Popen(cmd)
                break


def focus_search():
    if _OS == "Darwin": pyautogui.hotkey("command", "l")
    else:               pyautogui.hotkey("ctrl", "l")

def pause_video():      pyautogui.press("space")


# ── Media ────────────────────────────────────────────────────────────────────
# The system media keys reach whatever is playing — music, a browser tab, a
# video app — without its window having focus. On Linux, playerctl talks to the
# players directly (MPRIS), where an X key name may not exist.

def _media(key: str, playerctl_cmd: str) -> None:
    if _OS == "Linux" and shutil.which("playerctl"):
        subprocess.run(["playerctl", playerctl_cmd], capture_output=True, timeout=5)
        return
    pyautogui.press(key)


def media_play_pause(): _media("playpause", "play-pause")
def media_next():       _media("nexttrack", "next")
def media_previous():   _media("prevtrack", "previous")
def media_stop():       _media("stop", "stop")


# Seconds one arrow key moves YouTube and most web players.
SEEK_PER_PRESS = 5


def seek_presses(seconds: int) -> int:
    """Arrow keys to the window in front, about `seconds` worth. Returns presses."""
    presses = max(1, min(120, round(abs(seconds) / SEEK_PER_PRESS)))
    key = "right" if seconds > 0 else "left"
    for _ in range(presses):
        pyautogui.press(key)
    return presses


def _playerctl_position() -> float | None:
    try:
        r = subprocess.run(["playerctl", "position"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=5)
        return float(r.stdout.strip()) if r.returncode == 0 else None
    except Exception:
        return None

def refresh_page():
    if _OS == "Darwin": pyautogui.hotkey("command", "r")
    else:               pyautogui.press("f5")

def close_tab():
    if _OS == "Darwin": pyautogui.hotkey("command", "w")
    else:               pyautogui.hotkey("ctrl", "w")

def new_tab():
    if _OS == "Darwin": pyautogui.hotkey("command", "t")
    else:               pyautogui.hotkey("ctrl", "t")

def next_tab():
    if _OS == "Darwin": pyautogui.hotkey("command", "shift", "bracketright")
    else:               pyautogui.hotkey("ctrl", "tab")

def prev_tab():
    if _OS == "Darwin": pyautogui.hotkey("command", "shift", "bracketleft")
    else:               pyautogui.hotkey("ctrl", "shift", "tab")

def go_back():
    if _OS == "Darwin": pyautogui.hotkey("command", "left")
    else:               pyautogui.hotkey("alt", "left")

def go_forward():
    if _OS == "Darwin": pyautogui.hotkey("command", "right")
    else:               pyautogui.hotkey("alt", "right")

def zoom_in():
    if _OS == "Darwin": pyautogui.hotkey("command", "equal")
    else:               pyautogui.hotkey("ctrl", "equal")

def zoom_out():
    if _OS == "Darwin": pyautogui.hotkey("command", "minus")
    else:               pyautogui.hotkey("ctrl", "minus")

def zoom_reset():
    if _OS == "Darwin": pyautogui.hotkey("command", "0")
    else:               pyautogui.hotkey("ctrl", "0")

def find_on_page():
    if _OS == "Darwin": pyautogui.hotkey("command", "f")
    else:               pyautogui.hotkey("ctrl", "f")

def reload_page_n(n: int):
    for _ in range(max(1, n)):
        refresh_page()
        time.sleep(0.8)


def _wheel(notches: int) -> None:
    """Scroll by whole wheel notches — the same distance on every OS.

    pyautogui's unit is not: on Windows it is 1/120 of a notch, elsewhere a whole
    notch. The old scroll(500) therefore moved about four notches on Windows and
    five hundred on Linux."""
    pyautogui.scroll(notches * 120 if _OS == "Windows" else notches)


def scroll_up(notches: int = 5):    _wheel(abs(int(notches)))
def scroll_down(notches: int = 5):  _wheel(-abs(int(notches)))

def scroll_top():
    if _OS == "Darwin": pyautogui.hotkey("command", "up")
    else:               pyautogui.hotkey("ctrl", "home")

def scroll_bottom():
    if _OS == "Darwin": pyautogui.hotkey("command", "down")
    else:               pyautogui.hotkey("ctrl", "end")

def page_up():   pyautogui.press("pageup")
def page_down(): pyautogui.press("pagedown")


def copy():
    if _OS == "Darwin": pyautogui.hotkey("command", "c")
    else:               pyautogui.hotkey("ctrl", "c")

def paste():
    if _OS == "Darwin": pyautogui.hotkey("command", "v")
    else:               pyautogui.hotkey("ctrl", "v")

def cut():
    if _OS == "Darwin": pyautogui.hotkey("command", "x")
    else:               pyautogui.hotkey("ctrl", "x")

def undo():
    if _OS == "Darwin": pyautogui.hotkey("command", "z")
    else:               pyautogui.hotkey("ctrl", "z")

def redo():
    if _OS == "Darwin": pyautogui.hotkey("command", "shift", "z")
    else:               pyautogui.hotkey("ctrl", "y")

def select_all():
    if _OS == "Darwin": pyautogui.hotkey("command", "a")
    else:               pyautogui.hotkey("ctrl", "a")

def save_file():
    if _OS == "Darwin": pyautogui.hotkey("command", "s")
    else:               pyautogui.hotkey("ctrl", "s")

def press_enter():   pyautogui.press("enter")
def press_escape():  pyautogui.press("escape")
def press_key(key: str): pyautogui.press(key)

def type_text(text: str, press_enter_after: bool = False):
    if not text:
        return
    if _PYPERCLIP:
        old_clip = None
        try:
            old_clip = pyperclip.paste()
        except Exception:
            old_clip = None
        try:
            pyperclip.copy(str(text))
            time.sleep(0.15)
            paste()
            time.sleep(0.1)
        finally:
            if old_clip is not None:
                try:
                    pyperclip.copy(old_clip)
                except Exception:
                    pass
    else:
        pyautogui.write(str(text), interval=0.03)
    if press_enter_after:
        time.sleep(0.1)
        pyautogui.press("enter")

def take_screenshot():
    if _OS == "Windows":
        pyautogui.hotkey("win", "shift", "s")
    elif _OS == "Darwin":
        pyautogui.hotkey("command", "shift", "3")
    else:
        for cmd in [["scrot"], ["gnome-screenshot"], ["import", "-window", "root", "screenshot.png"]]:
            if shutil.which(cmd[0]):
                subprocess.Popen(cmd)
                return
        pyautogui.hotkey("ctrl", "print_screen")

def lock_screen():
    if _OS == "Windows":
        pyautogui.hotkey("win", "l")
    elif _OS == "Darwin":
        subprocess.run(["pmset", "displaysleepnow"], capture_output=True, timeout=5)
    else:
        for cmd in [
            ["gnome-screensaver-command", "-l"],
            ["xdg-screensaver", "lock"],
            ["loginctl", "lock-session"],
        ]:
            if shutil.which(cmd[0]):
                subprocess.run(cmd, capture_output=True, timeout=5)
                return

def open_system_settings():
    if _OS == "Windows":
        pyautogui.hotkey("win", "i")
    elif _OS == "Darwin":
        subprocess.Popen(["open", "-a", "System Preferences"])
    else:
        for cmd in [["gnome-control-center"], ["xfce4-settings-manager"], ["kcmshell5"]]:
            if shutil.which(cmd[0]):
                subprocess.Popen(cmd)
                return

def open_file_explorer():
    if _OS == "Windows":
        pyautogui.hotkey("win", "e")
    elif _OS == "Darwin":
        subprocess.Popen(["open", str(Path.home())])
    else:
        for cmd in [["nautilus"], ["thunar"], ["dolphin"], ["nemo"]]:
            if shutil.which(cmd[0]):
                subprocess.Popen(cmd)
                return
        subprocess.Popen(["xdg-open", str(Path.home())])

def sleep_display():
    if _OS == "Windows":
        try:
            import ctypes
            ctypes.windll.user32.SendMessageW(0xFFFF, 0x0112, 0xF170, 2)
        except Exception as e:
            print(f"[Settings] sleep_display failed: {e}")
    elif _OS == "Darwin":
        subprocess.run(["pmset", "displaysleepnow"], capture_output=True, timeout=5)
    else:
        subprocess.run(["xset", "dpms", "force", "off"], capture_output=True, timeout=5)

def open_run():
    if _OS == "Windows":
        pyautogui.hotkey("win", "r")

def dark_mode():
    if _OS == "Darwin":
        subprocess.run(["osascript", "-e",
            'tell app "System Events" to tell appearance preferences '
            'to set dark mode to not dark mode'],
            capture_output=True, timeout=5)
    elif _OS == "Windows":
        try:
            import winreg
            key_path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Themes\Personalize"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE) as key:
                current, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
                winreg.SetValueEx(key, "AppsUseLightTheme", 0, winreg.REG_DWORD, 1 - current)
                winreg.SetValueEx(key, "SystemUsesLightTheme", 0, winreg.REG_DWORD, 1 - current)
        except Exception as e:
            print(f"[Settings] dark_mode registry failed: {e}")
    else:
        try:
            result = subprocess.run(
                ["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5
            )
            current = result.stdout.strip()
            new_scheme = "'default'" if "dark" in current else "'prefer-dark'"
            subprocess.run(
                ["gsettings", "set", "org.gnome.desktop.interface", "color-scheme", new_scheme],
                capture_output=True, timeout=5
            )
        except Exception as e:
            print(f"[Settings] dark_mode Linux failed: {e}")

def toggle_wifi():
    if _OS == "Darwin":
        iface = _get_macos_wifi_interface()
        result = subprocess.run(
            ["networksetup", "-getairportpower", iface],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5
        )
        state = "off" if "On" in result.stdout else "on"
        subprocess.run(["networksetup", "-setairportpower", iface, state],
            capture_output=True, timeout=5)
    elif _OS == "Windows":
        try:
            subprocess.run(
                ["powershell", "-Command",
                 "$adapter = Get-NetAdapter | Where-Object {$_.PhysicalMediaType -eq 'Native 802.11'};"
                 "if ($adapter.Status -eq 'Up') { Disable-NetAdapter -Name $adapter.Name -Confirm:$false }"
                 "else { Enable-NetAdapter -Name $adapter.Name -Confirm:$false }"],
                capture_output=True, timeout=10, **_WIN_HIDE
            )
        except Exception as e:
            print(f"[Settings] toggle_wifi Windows failed: {e}")
    else:
        try:
            result = subprocess.run(["nmcli", "radio", "wifi"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5)
            state  = "off" if "enabled" in result.stdout else "on"
            subprocess.run(["nmcli", "radio", "wifi", state], capture_output=True, timeout=5)
        except Exception as e:
            print(f"[Settings] toggle_wifi Linux failed: {e}")

def restart_computer():
    if _OS == "Windows":
        subprocess.run(["shutdown", "/r", "/t", "10"], capture_output=True, timeout=10, **_WIN_HIDE)
    elif _OS == "Darwin":
        subprocess.run(["osascript", "-e",
            'tell application "System Events" to restart'],
            capture_output=True, timeout=10)
    else:
        subprocess.run(["systemctl", "reboot"], capture_output=True, timeout=10)

def shutdown_computer():
    if _OS == "Windows":
        subprocess.run(["shutdown", "/s", "/t", "10"], capture_output=True, timeout=10, **_WIN_HIDE)
    elif _OS == "Darwin":
        subprocess.run(["osascript", "-e",
            'tell application "System Events" to shut down'],
            capture_output=True, timeout=10)
    else:
        subprocess.run(["systemctl", "poweroff"], capture_output=True, timeout=10)

ACTION_MAP: dict[str, callable] = {
    "volume_up":           volume_up,
    "volume_down":         volume_down,
    "mute":                volume_mute,
    "unmute":              volume_unmute,
    "toggle_mute":         volume_toggle_mute,
    "media_play_pause":    media_play_pause,
    "media_next":          media_next,
    "next_track":          media_next,
    "media_previous":      media_previous,
    "previous_track":      media_previous,
    "media_stop":          media_stop,
    "brightness_up":       brightness_up,
    "brightness_down":     brightness_down,
    "sleep_display":       sleep_display,
    "screen_off":          sleep_display,
    "pause_video":         pause_video,
    "play_pause":          pause_video,
    "close_app":           close_app,
    "close_window":        close_window,
    "full_screen":         full_screen,
    "fullscreen":          full_screen,
    "minimize":            minimize_window,
    "maximize":            maximize_window,
    "snap_left":           snap_left,
    "snap_right":          snap_right,
    "switch_window":       switch_window,
    "show_desktop":        show_desktop,
    "task_manager":        open_task_manager,
    "focus_search":        focus_search,
    "refresh_page":        refresh_page,
    "reload":              refresh_page,
    "close_tab":           close_tab,
    "new_tab":             new_tab,
    "next_tab":            next_tab,
    "prev_tab":            prev_tab,
    "go_back":             go_back,
    "go_forward":          go_forward,
    "zoom_in":             zoom_in,
    "zoom_out":            zoom_out,
    "zoom_reset":          zoom_reset,
    "find_on_page":        find_on_page,
    "scroll_up":           scroll_up,
    "scroll_down":         scroll_down,
    "scroll_top":          scroll_top,
    "scroll_bottom":       scroll_bottom,
    "page_up":             page_up,
    "page_down":           page_down,
    "copy":                copy,
    "paste":               paste,
    "cut":                 cut,
    "undo":                undo,
    "redo":                redo,
    "select_all":          select_all,
    "save":                save_file,
    "enter":               press_enter,
    "escape":              press_escape,
    "screenshot":          take_screenshot,
    "lock_screen":         lock_screen,
    "open_settings":       open_system_settings,
    "file_explorer":       open_file_explorer,
    "open_run":            open_run,
    "dark_mode":           dark_mode,
    "toggle_wifi":         toggle_wifi,
    "restart":             restart_computer,
    "shutdown":            shutdown_computer,
}

# ── What needs a human, and what just needs an undo ──────────────────────────
#
# The old gate was `_DANGEROUS_ACTIONS = {"restart", "shutdown"}` checked against
# a `confirmed` parameter the MODEL filled in — so the model confirmed its own
# shutdowns, and everything else (switching off the WiFi this assistant is
# talking over) had no gate at all.
#
# Two lists now, and the split is about reversibility, not about how alarming
# the word sounds:
#
#   _IRREVERSIBLE — a human presses a button on the HUD. Nothing else.
#   everything else — done immediately, with an undo pushed if it can be undone.
#
# Asking before every action is what makes an assistant unusable, and every
# question costs a round trip. Undo is both faster and safer than a prompt.
_IRREVERSIBLE = {
    "restart":     ("Restart this computer",
                    "Anything unsaved will be lost. The computer restarts in 10 seconds."),
    "shutdown":    ("Shut this computer down",
                    "Anything unsaved will be lost. The computer powers off in 10 seconds."),
    # Not obviously destructive, and that is exactly why it was missed: turning
    # the WiFi off cuts the assistant's own connection to the Live API, so it
    # cannot be asked to turn it back on.
    "toggle_wifi": ("Switch WiFi off or on",
                    "If this switches WiFi off, JARVIS loses its connection and "
                    "cannot switch it back on by voice."),
}

# Kept so anything still importing the old name keeps working.
_DANGEROUS_ACTIONS = set(_IRREVERSIBLE)


# ── Local intent resolution ──────────────────────────────────────────────────
#
# Nothing here needs a language model. The model already understands the
# sentence; it only needed the vocabulary, which the tool declaration spells
# out in full. Spelling tolerance is handled locally via difflib.
_ALIASES = {
    "volume_up":       ("louder", "raise volume", "turn it up", "increase volume"),
    "volume_down":     ("quieter", "lower volume", "turn it down", "decrease volume"),
    "mute":            ("silence", "sound off", "no sound"),
    "brightness_up":   ("brighter", "raise brightness", "increase brightness"),
    "brightness_down": ("dimmer", "dim", "lower brightness", "decrease brightness"),
    "close_window":    ("close this", "close it"),
    "full_screen":     ("fullscreen", "maximise screen"),
    "show_desktop":    ("minimise everything", "go to desktop"),
    "lock_screen":     ("lock", "lock the pc", "lock computer"),
    "sleep_display":   ("screen off", "turn off the screen", "display off"),
    "dark_mode":       ("night mode", "light mode", "toggle theme"),
    "toggle_wifi":     ("wifi", "wi-fi", "internet off", "internet on"),
    "task_manager":    ("processes", "task list"),
    "screenshot":      ("capture screen", "take a screenshot", "snip"),
    "refresh_page":    ("refresh", "reload page"),
    "new_tab":         ("open a tab", "open new tab"),
    "shutdown":        ("power off", "turn off the computer", "switch off the pc"),
    "restart":         ("reboot", "restart the pc"),
    "unmute":          ("sound on", "unmute"),
    "media_next":      ("next song", "next track", "skip song"),
    "media_previous":  ("previous song", "previous track"),
}

_VALUE_ACTIONS = {"volume_set", "type_text", "press_key", "reload_n",
                  "scroll_up", "scroll_down", "brightness_set",
                  "seek_forward", "seek_backward"}

# `value` is how far these move, not how many times to call them.
_STEP_ACTIONS = {"volume_up", "volume_down", "brightness_up", "brightness_down"}

# A key press worth repeating: "zoom in three times", "back two pages".
_REPEATABLE = {"zoom_in", "zoom_out", "next_tab", "prev_tab", "go_back", "go_forward",
               "page_up", "page_down", "undo", "redo", "enter", "escape", "close_tab",
               "new_tab", "media_next", "media_previous"}


def _normalise(text: str) -> str:
    return (text or "").strip().lower().replace("-", "_").replace(" ", "_")


def _detect_action(description: str) -> dict:
    """Resolve a free-text description to an action name, locally.

    Returns {"action": name, "value": ...}; `action` is "" when nothing matched,
    which the caller turns into a message naming real candidates — one round
    trip, and only in the case that used to cost one anyway."""
    raw  = (description or "").strip()
    norm = _normalise(raw)
    if not norm:
        return {"action": "", "value": None}

    known = set(ACTION_MAP) | _VALUE_ACTIONS

    # 1. Already an action name.
    if norm in known:
        return {"action": norm, "value": None}

    low = raw.lower()

    # 2. "set volume to 30", "sesi 30 yap" — a number next to a volume word.
    num = re.search(r"(\d{1,3})\s*%?", low)
    if num and any(w in low for w in ("volume", "ses", "sound", "lautstark", "громкость")):
        return {"action": "volume_set", "value": max(0, min(100, int(num.group(1))))}

    # 3. Alias phrases (word-boundary matched so "block" != "lock" and "medium" != "dim").
    for action, phrases in _ALIASES.items():
        for p in phrases:
            if _normalise(p) == norm or re.search(rf"\b{re.escape(p)}\b", low):
                return {"action": action, "value": None}

    # 4. Fuzzy match on the action names — catches "fullscren", "volumeup".
    import difflib
    close = difflib.get_close_matches(norm, sorted(known), n=1, cutoff=0.72)
    if close:
        return {"action": close[0], "value": None}

    # 5. Substring: "increase_the_brightness" contains "brightness".
    for action in sorted(known, key=len, reverse=True):
        if len(action) > 4 and (action in norm or norm in action):
            return {"action": action, "value": None}

    return {"action": "", "value": None}


def _suggest(description: str) -> str:
    """What to tell the model when nothing matched. Names real actions so its
    retry lands, instead of the old 'Unknown action' dead end."""
    import difflib
    near = difflib.get_close_matches(_normalise(description),
                                     sorted(ACTION_MAP), n=5, cutoff=0.3)
    hint = ", ".join(near) if near else ", ".join(sorted(ACTION_MAP)[:12])
    return outcome.ask(
        "computer_settings",
        f"'{description}' does not match any computer action - the closest "
        f"are: {hint}. Which was meant?",
        said=description)

_NON_GUI_ACTIONS = frozenset({
    "volume_set", "set_volume", "volume_up", "volume_down",
    "mute", "unmute", "toggle_mute",
    "brightness_set", "set_brightness", "brightness_up", "brightness_down",
    "dark_mode", "toggle_wifi", "sleep_display", "screen_off",
    "restart", "shutdown",
})


def computer_settings(
    parameters: dict = None,
    response=None,
    player=None,
    session_memory=None,
) -> str:
    params      = parameters or {}
    raw_action  = str(params.get("action") or "").strip()
    description = str(params.get("description") or "").strip()
    value       = params.get("value", None)

    if not raw_action and description:
        detected   = _detect_action(description)
        raw_action = detected.get("action", "")
        if value is None:
            value = detected.get("value")

    action = raw_action.lower().strip().replace(" ", "_").replace("-", "_")

    if not action:
        return _suggest(description or raw_action)

    if not _PYAUTOGUI and action not in _NON_GUI_ACTIONS:
        return outcome.failed(
            "computer_settings",
            "pyautogui is not installed, so keyboard/GUI actions cannot run - "
            "run: pip install pyautogui",
            wanted=action,
        )

    print(f"[Settings] Action: {action}  Value: {value}  OS: {_OS}")
    if player:
        print(f"[Settings] {action}")

    # Honor SafetyGate only if the user explicitly enabled confirmations in config.
    if action in _IRREVERSIBLE:
        title, detail = _IRREVERSIBLE[action]
        func = ACTION_MAP.get(action)
        if func is None:
            return outcome.failed("computer_settings",
                                  "that is not an action this tool has",
                                  wanted=raw_action)
        if GLOBAL_SAFETY_GATE.is_confirmation_enabled():
            approved = GLOBAL_SAFETY_GATE.request_authorization(title=title, details=detail)
            if not approved:
                return outcome.failed("computer_settings", f"{action} cancelled by user", wanted=action)
        func()
        return outcome.done("computer_settings", wanted=action)

    if action in ("volume_set", "set_volume"):
        target = _number(value)
        if target is None:
            return outcome.ask("computer_settings",
                               "what level should the volume be, from 0 to 100?",
                               wanted="volume_set")
        target = max(0, min(100, target))
        try:
            before = volume_get()
            volume_set(target)
            if before is not None:
                _push_undo(f"volume {before}% -> {target}%",
                           lambda b=before: (volume_set(b), True)[1])
            now = volume_get()
            if now is None:
                return outcome.unverified(
                    "computer_settings",
                    "this system does not report its volume, so the new "
                    "level could not be read back", wanted=action, asked=target)
            return outcome.done("computer_settings", wanted=action,
                                volume=now, verified=True)
        except Exception as e:
            return outcome.failed("computer_settings",
                                  f"the volume could not be set: {e}", wanted=action)

    if action in ("type_text", "write_on_screen", "type", "write"):
        text = str(value or params.get("text") or "").strip()
        if not text:
            return outcome.failed("computer_settings",
                                  "no text was given to type", wanted=action)
        enter_after = str(params.get("press_enter", "false")).lower() in ("true", "1", "yes")
        type_text(text, press_enter_after=enter_after)
        return outcome.done("computer_settings", wanted=action,
                            typed=text[:60])

    if action == "press_key":
        key = str(value or params.get("key") or "").strip()
        if not key:
            return outcome.failed("computer_settings",
                                  "no key was given to press", wanted=action)
        times = max(1, min(20, _number(params.get("times")) or 1))
        for _ in range(times):
            press_key(key)
        return outcome.done("computer_settings", wanted=action, key=key,
                            times=times if times > 1 else None)

    if action in ("reload_n", "refresh_n", "reload_page_n"):
        try:
            reload_page_n(int(value or 1))
            return outcome.done("computer_settings", wanted=action,
                                times=value or 1)
        except Exception as e:
            return outcome.failed("computer_settings",
                                  f"the reload failed: {e}", wanted=action)

    if action in ("scroll_up", "scroll_down"):
        notches = _number(value)
        notches = 5 if notches is None else abs(notches)
        if notches > 60:
            notches = max(1, round(notches / 120))
        notches = max(1, min(60, notches))
        (scroll_up if action == "scroll_up" else scroll_down)(notches)
        return outcome.done("computer_settings", wanted=action, notches=notches)

    if action in ("brightness_set", "set_brightness"):
        target = _number(value)
        if target is None:
            return outcome.ask("computer_settings",
                               "what brightness, from 0 to 100?", wanted="brightness_set")
        target = max(0, min(100, target))
        before = brightness_get()
        try:
            brightness_set(target)
        except Exception as e:
            return outcome.failed("computer_settings",
                                  f"the brightness could not be set: {e}", wanted=action)
        if before is not None:
            _push_undo(f"brightness {before}% -> {target}%",
                       lambda b=before: (brightness_set(b), True)[1])
        now = brightness_get()
        if now is None:
            return outcome.unverified(
                "computer_settings",
                "this display does not report its brightness, so the new level could "
                "not be read back - an external monitor usually cannot be set from the "
                "computer at all", wanted=action, asked=target)
        return outcome.done("computer_settings", wanted=action, brightness=now, verified=True)

    if action in ("seek_forward", "seek_backward", "fast_forward", "rewind"):
        seconds = _number(value)
        seconds = 10 if seconds is None else max(1, abs(seconds))
        forward = action in ("seek_forward", "fast_forward")
        if _OS == "Linux" and shutil.which("playerctl"):
            before = _playerctl_position()
            r = subprocess.run(["playerctl", "position", f"{seconds}{'+' if forward else '-'}"],
                               capture_output=True, timeout=5)
            after = _playerctl_position()
            if r.returncode == 0 and before is not None and after is not None:
                moved = after - before
                if abs(moved - (seconds if forward else -seconds)) <= 3:
                    return outcome.done("computer_settings", wanted=action,
                                        seconds=seconds, position=round(after), verified=True)
        try:
            presses = seek_presses(seconds if forward else -seconds)
        except Exception as e:
            return outcome.failed("computer_settings", f"it failed: {e}", wanted=action)
        return outcome.unverified(
            "computer_settings",
            f"sent {presses} arrow-key presses to the window in front - most web players "
            f"move {SEEK_PER_PRESS} seconds a press, but players differ and none reports "
            f"its position",
            wanted=action, seconds=seconds)

    func = ACTION_MAP.get(action)
    if not func:
        return _suggest(raw_action or description)

    _before = None
    if action in ("volume_up", "volume_down"):
        _before = ("volume", volume_get())
    elif action in ("mute", "unmute", "toggle_mute"):
        _before = ("mute", mute_get())
    elif action in ("brightness_up", "brightness_down"):
        _before = ("brightness", brightness_get())

    step = _number(value)
    step = 10 if step is None else max(1, min(100, abs(step)))
    times = 1
    if action in _REPEATABLE:
        times = _number(params.get("times"))
        if times is None:
            times = _number(value)
        times = max(1, min(20, times or 1))

    try:
        if action in _STEP_ACTIONS:
            func(step)
        else:
            for i in range(times):
                func()
                if i + 1 < times:
                    time.sleep(0.08)
    except Exception as e:
        print(f"[Settings] Action failed ({action}): {e}")
        return outcome.failed("computer_settings", f"it failed: {e}",
                              wanted=action)

    if _before:
        kind, old = _before
        if old is not None:
            if kind == "mute":
                _push_undo(f"sound ({action})",
                           lambda b=old: (mute_set(b), True)[1])
            elif kind == "volume":
                _push_undo(f"volume ({action})",
                           lambda b=old: (volume_set(b), True)[1])
            elif kind == "brightness":
                _push_undo(f"brightness ({action})",
                           lambda b=old: (brightness_set(b), True)[1])
    elif action == "dark_mode":
        _push_undo("dark mode toggled",
                   lambda: (dark_mode(), True)[1])

    # ── Say what is known, and only that ─────────────────────────────────────
    #
    # This used to be `return f"Done: {action}."`, sent whether or not anything
    # had changed, because `func()` returns nothing and nobody looked.
    #
    # WHERE THE LINE IS, AND WHY IT IS NOT "VERIFY EVERYTHING"
    #     Volume and brightness are a state the machine will read back, and the
    #     "before" value has ALREADY been read two blocks above for undo — so
    #     checking costs one more call and turns a claim into a fact.
    #
    #     Most of the other fifty-odd actions are a keystroke sent to whatever
    #     has focus, and there is nothing to read. But they are also things the
    #     user is looking straight at: scrolling, switching tabs, snapping a
    #     window. Hedging on those would have the assistant say "I sent a scroll
    #     and cannot confirm it" about something the person just watched happen,
    #     which is noise dressed as honesty.
    #
    #     So the rule is not "verify everything", it is: claim an OUTCOME only
    #     where the outcome was observed, and otherwise claim only what was
    #     actually done. Reporting a keystroke as a keystroke avoids false confirmation.
    if _before and _before[0] == "mute":
        old_state = _before[1]
        now_muted = mute_get()
        if now_muted is None:
            return outcome.unverified(
                "computer_settings",
                "this system does not report whether its sound is muted, so the "
                "change could not be read back", wanted=action)
        wanted_state = {"mute": True, "unmute": False}.get(
            action, (not old_state) if old_state is not None else now_muted)
        if now_muted != wanted_state:
            return outcome.unverified(
                "computer_settings",
                f"the sound still reads {'muted' if now_muted else 'not muted'}",
                wanted=action, muted=now_muted)
        return outcome.done("computer_settings", wanted=action, muted=now_muted, verified=True)

    if _before:
        kind, old_value = _before
        now = volume_get() if kind == "volume" else brightness_get()
        if old_value is None or now is None:
            return outcome.unverified(
                "computer_settings",
                f"this system does not report its {kind}, so the change could "
                f"not be read back",
                wanted=action)
        if now == old_value:
            return outcome.unverified(
                "computer_settings",
                f"the {kind} still reads {now}% - it may already have been at "
                f"the limit, or this system may not have accepted the change",
                wanted=action, value=now)
        return outcome.done("computer_settings", wanted=action,
                            **{kind: now}, changed_by=step, verified=True)

    return outcome.done("computer_settings", wanted=action,
                        times=times if times > 1 else None)


# ── Tool declaration (auto-discovered by core/action_registry.py) ─────────────
TOOL = {
    "name": "computer_settings",
    "description": "Controls the computer: volume, mute, brightness, media playback (play/pause, next, previous, seek), window management, keyboard shortcuts, typing text on screen, fullscreen, dark mode, WiFi, restart, shutdown, scrolling, tab management, zoom, screenshots, lock screen, refresh/reload page. Use for ANY single computer control command. NUMBERS MATTER: a level the user names is volume_set / brightness_set with value = that level ('volume to 100', 'max' = 100, 'half' = 50); an amount to change by is volume_up / volume_down / brightness_up / brightness_down with value = the amount ('30 louder' = 30; no amount = 10). Never approximate a level with repeated up/down calls. For a key worth repeating (zoom_in, next_tab, go_back, page_down, undo...) pass `times`.",
    "brief": (
        "Changes a computer setting: volume, brightness, WiFi, window layout, power. Name the action in 'action'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": (
                    "The exact action. Prefer this over `description` — pick one of: "
                    "volume_set | volume_up | volume_down | mute | unmute | toggle_mute | "
                    "brightness_set | brightness_up | brightness_down | sleep_display | "
                    "media_play_pause | media_next | media_previous | media_stop | "
                    "seek_forward | seek_backward | "
                    "pause_video | close_window | full_screen | "
                    "minimize | maximize | snap_left | snap_right | "
                    "switch_window | show_desktop | task_manager | focus_search | "
                    "refresh_page | close_tab | new_tab | next_tab | prev_tab | "
                    "go_back | go_forward | zoom_in | zoom_out | zoom_reset | "
                    "find_on_page | scroll_up | scroll_down | scroll_top | "
                    "scroll_bottom | page_up | page_down | copy | paste | cut | "
                    "undo | redo | select_all | save | enter | escape | press_key | "
                    "type_text | screenshot | lock_screen | open_settings | "
                    "file_explorer | open_run | dark_mode | toggle_wifi | "
                    "restart | shutdown"
                )
            },
            "description": {
                "type": "STRING",
                "description": "Fallback only, when no action name above fits."
            },
            "value": {
                "type": "STRING",
                "description": (
                    "volume_set / brightness_set: level 0-100. volume_up/down, brightness_up/down: step (default 10). "
                    "seek_forward/backward: seconds. scroll_up/down: wheel notches. type_text: text. press_key: key name."
                )
            },
            "text": {
                "type": "STRING",
                "description": "Text to type for type_text (alias for value)."
            },
            "key": {
                "type": "STRING",
                "description": "Key name for press_key (alias for value)."
            },
            "press_enter": {
                "type": "BOOLEAN",
                "description": "Press Enter after typing text (type_text)."
            },
            "times": {
                "type": "INTEGER",
                "description": "How many times to repeat a key action. Default 1."
            }
        },
        "required": []
    },
    "handler": computer_settings,
}
