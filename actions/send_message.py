from __future__ import annotations

import platform
import subprocess
import threading
import time
import webbrowser

from core import outcome
from core.lazyimport import LazyModule, installed

_PYAUTOGUI = installed("pyautogui")
_PYPERCLIP = installed("pyperclip")


def _configure_pyautogui(module) -> None:
    module.FAILSAFE = True
    module.PAUSE    = 0.06


pyautogui = LazyModule("pyautogui", _configure_pyautogui)
pyperclip = LazyModule("pyperclip")

_SEND_LOCK = threading.Lock()


def _get_os() -> str:
    from config import get_os
    return get_os()


def _require_pyautogui():
    if not _PYAUTOGUI:
        raise RuntimeError("PyAutoGUI not installed. Run: pip install pyautogui")


def _clipboard_seq_win() -> int | None:
    if platform.system() != "Windows":
        return None
    try:
        import ctypes
        return int(ctypes.windll.user32.GetClipboardSequenceNumber())
    except Exception:
        return None


def _paste_text(text: str) -> None:
    _require_pyautogui()
    os_name = _get_os()
    paste_hotkey = ("command", "v") if os_name == "mac" else ("ctrl", "v")

    if _PYPERCLIP:
        prev_clip = None
        try:
            prev_clip = pyperclip.paste()
        except Exception:
            prev_clip = None
        seq_after_copy = None
        try:
            pyperclip.copy(text)
            seq_after_copy = _clipboard_seq_win()
            time.sleep(0.15)
            pyautogui.hotkey(*paste_hotkey)
            time.sleep(0.12)
        finally:
            if prev_clip is not None:
                cur_seq = _clipboard_seq_win()
                if seq_after_copy is None or cur_seq == seq_after_copy:
                    try:
                        pyperclip.copy(prev_clip)
                    except Exception:
                        pass
    else:
        pyautogui.write(text, interval=0.03)


def _clear_and_paste(text: str) -> None:
    _require_pyautogui()
    os_name = _get_os()
    select_all = ("command", "a") if os_name == "mac" else ("ctrl", "a")
    pyautogui.hotkey(*select_all)
    time.sleep(0.1)
    pyautogui.press("delete")
    time.sleep(0.1)
    _paste_text(text)


def _foreground_title() -> str:
    if platform.system() != "Windows":
        return ""
    try:
        import ctypes
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return ""
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return ""
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        return buf.value.strip().lower()
    except Exception:
        return ""


def _wait_for_foreground_hint(app_hint: str, timeout: float = 3.0) -> bool:
    if platform.system() != "Windows":
        return True
    needle = (app_hint or "").lower().strip()
    if not needle:
        return True
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        title = _foreground_title()
        if needle in title:
            return True
        time.sleep(0.2)
    return False


def _open_app(app_name: str) -> bool:
    _require_pyautogui()
    os_name = _get_os()

    try:
        if os_name == "windows":
            pyautogui.press("win")
            time.sleep(0.5)
            _paste_text(app_name)
            time.sleep(0.6)
            pyautogui.press("enter")
            time.sleep(2.0)
            return True
        elif os_name == "mac":
            result = subprocess.run(
                ["open", "-a", app_name],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10,
            )
            if result.returncode != 0:
                result = subprocess.run(
                    ["open", "-a", f"{app_name}.app"],
                    capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10,
                )
            time.sleep(2.0)
            return result.returncode == 0
        else:
            launched = False
            for launcher in (["gtk-launch", app_name.lower()], [app_name.lower()]):
                try:
                    subprocess.Popen(
                        launcher,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    launched = True
                    break
                except FileNotFoundError:
                    continue
            time.sleep(2.0)
            return launched
    except Exception as e:
        print(f"[SendMessage] Could not open {app_name}: {e}")
        return False


def _open_browser_url(url: str) -> bool:
    try:
        opened = bool(webbrowser.open(url))
        if opened:
            time.sleep(4.0)
        return opened
    except Exception as e:
        print(f"[SendMessage] Could not open browser: {e}")
        return False


def _search_in_app(query: str) -> None:
    _require_pyautogui()
    os_name = _get_os()
    search_hotkey = ("command", "f") if os_name == "mac" else ("ctrl", "f")
    pyautogui.hotkey(*search_hotkey)
    time.sleep(0.5)
    _clear_and_paste(query)
    time.sleep(1.0)


def _desktop_send(app_name: str, receiver: str, message: str) -> str:
    if not _open_app(app_name):
        return outcome.failed(
            "send_message",
            f"{app_name} could not be opened, so nothing was typed and no message was sent",
            platform=app_name, to=receiver,
        )

    if not _wait_for_foreground_hint(app_name, timeout=3.0):
        return outcome.failed(
            "send_message",
            f"{app_name} did not take foreground focus, so nothing was typed to avoid sending into the wrong window",
            platform=app_name, to=receiver,
        )

    time.sleep(0.6)
    _search_in_app(receiver)
    pyautogui.press("enter")
    time.sleep(0.8)

    if not _wait_for_foreground_hint(app_name, timeout=1.0):
        return outcome.failed(
            "send_message",
            f"{app_name} lost focus before typing the message",
            platform=app_name, to=receiver,
        )

    _paste_text(message)
    time.sleep(0.2)
    pyautogui.press("enter")
    time.sleep(0.3)

    return outcome.unverified(
        "send_message",
        f"the message was typed into {app_name} without read-back confirmation - check {app_name} to verify it sent",
        platform=app_name, to=receiver,
    )


def _send_whatsapp(receiver: str, message: str) -> str:
    return _desktop_send("WhatsApp", receiver, message)


def _send_telegram(receiver: str, message: str) -> str:
    return _desktop_send("Telegram", receiver, message)


def _send_signal(receiver: str, message: str) -> str:
    return _desktop_send("Signal", receiver, message)


def _send_discord(receiver: str, message: str) -> str:
    return _desktop_send("Discord", receiver, message)


def _send_instagram(receiver: str, message: str) -> str:
    _require_pyautogui()
    if not _open_browser_url("https://www.instagram.com/direct/new/"):
        return outcome.failed(
            "send_message",
            "Instagram could not be opened in the browser, so nothing was sent",
            platform="Instagram", to=receiver,
        )

    _paste_text(receiver)
    time.sleep(1.5)
    pyautogui.press("down")
    time.sleep(0.3)
    pyautogui.press("enter")
    time.sleep(0.4)
    for _ in range(4):
        pyautogui.press("tab")
        time.sleep(0.15)
    pyautogui.press("enter")
    time.sleep(2.0)
    _paste_text(message)
    time.sleep(0.2)
    pyautogui.press("enter")
    time.sleep(0.3)

    return outcome.unverified(
        "send_message",
        "the message was typed into Instagram in the browser without read-back confirmation",
        platform="Instagram", to=receiver,
    )


def _send_messenger(receiver: str, message: str) -> str:
    _require_pyautogui()
    if not _open_browser_url("https://www.messenger.com/"):
        return outcome.failed(
            "send_message",
            "Messenger could not be opened in the browser, so nothing was sent",
            platform="Messenger", to=receiver,
        )

    _search_in_app(receiver)
    time.sleep(0.5)
    pyautogui.press("down")
    time.sleep(0.3)
    pyautogui.press("enter")
    time.sleep(1.0)
    _paste_text(message)
    time.sleep(0.2)
    pyautogui.press("enter")
    time.sleep(0.3)

    return outcome.unverified(
        "send_message",
        "the message was typed into Messenger in the browser without read-back confirmation",
        platform="Messenger", to=receiver,
    )


_PLATFORM_MAP = [
    ({"whatsapp", "wp", "wapp"},      "WhatsApp",  _send_whatsapp),
    ({"telegram", "tg"},              "Telegram",  _send_telegram),
    ({"instagram", "ig", "insta"},    "Instagram", _send_instagram),
    ({"signal"},                      "Signal",    _send_signal),
    ({"discord"},                     "Discord",   _send_discord),
    ({"messenger", "facebook", "fb"}, "Messenger", _send_messenger),
]


def _resolve_platform(platform_str: str):
    key = str(platform_str or "").lower().strip()
    for keywords, label, handler in _PLATFORM_MAP:
        if any(k in key for k in keywords):
            return label, handler
    return "", None


def send_message(
    parameters: dict,
    response=None,
    player=None,
    session_memory=None,
) -> str:
    params       = parameters or {}
    receiver     = str(params.get("receiver") or "").strip()
    message_text = str(params.get("message_text") or "").strip()
    platform_raw = str(params.get("platform") or "whatsapp").strip()

    if not receiver:
        return outcome.failed("send_message", "no recipient was given")
    if not message_text:
        return outcome.failed("send_message", "no message text was given", to=receiver)

    platform_label, handler = _resolve_platform(platform_raw)
    if handler is None:
        return outcome.failed(
            "send_message",
            f"unsupported messaging platform '{platform_raw}' (supported: WhatsApp, Telegram, Instagram, Signal, Discord, Messenger)",
            to=receiver, platform=platform_raw,
        )

    if not _PYAUTOGUI:
        return outcome.failed(
            "send_message",
            "PyAutoGUI is not installed, so the desktop cannot be driven - run: pip install pyautogui",
            to=receiver, platform=platform_label,
        )

    preview = message_text[:50] + ("..." if len(message_text) > 50 else "")
    print(f"[SendMessage] {platform_label} -> {receiver}: {preview}")
    if player:
        player.write_log(f"[msg] {platform_label} -> {receiver}")

    threading.Thread(
        target=_send_and_report,
        args=(player, platform_label, handler, receiver, message_text),
        daemon=True, name="send-message",
    ).start()

    return outcome.started("send_message", platform=platform_label, to=receiver)


def _send_and_report(player, platform_label: str, handler, receiver: str, message_text: str) -> None:
    try:
        with _SEND_LOCK:
            result = handler(receiver, message_text)
    except Exception as exc:
        print(f"[SendMessage] {type(exc).__name__}: {exc}")
        result = outcome.failed(
            "send_message", f"it failed: {exc}",
            to=receiver, platform=platform_label,
        )

    verified = result.startswith(f"status={outcome.DONE} ")
    print(f"[SendMessage] {'OK' if verified else 'WARN'} {result[:160]}")
    if player and outcome.is_problem(result):
        player.write_log(f"[msg] could not confirm the message to {receiver} — see the terminal")

    if verified:
        return

    if player and hasattr(player, "request_say"):
        try:
            player.request_say(
                "Tell the user, in one or two short sentences in their own "
                "language, exactly what this says happened — and if it says "
                "the message was not sent or not confirmed, say that plainly: " + result
            )
        except Exception:
            pass


# ── Tool declaration (auto-discovered by core/action_registry.py) ─────────────
TOOL = {
    "name": "send_message",
    "description": (
        "Sends a text message via WhatsApp, Telegram, Instagram, Signal, Discord, or Messenger. "
        "This tool answers immediately and sends in the background. On status=started say only "
        "that you are sending it, never that it is sent. Never tell the user a message was sent "
        "unless the result said status=done."
    ),
    "tier": "core",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "receiver": {
                "type": "STRING",
                "description": "Recipient contact name"
            },
            "message_text": {
                "type": "STRING",
                "description": "The message to send"
            },
            "platform": {
                "type": "STRING",
                "description": "Platform: WhatsApp, Telegram, Instagram, Signal, Discord, or Messenger"
            }
        },
        "required": [
            "receiver",
            "message_text",
            "platform"
        ]
    },
    "handler": send_message,
}
