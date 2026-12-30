"""
JARVIS - Dynamic Island Edition CLI Companion & Diagnostics Hub
Provides live diagnostics, voice verification, headless mobile bridge, and architecture summary.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import platform
import subprocess
import sys
import threading
import time
from pathlib import Path

for _stream_name in ("stdout", "stderr"):
    _stream = getattr(sys, _stream_name, None)
    if _stream is not None and hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

BANNER = r"""
     ██╗ █████╗ ██████╗ ██╗   ██╗██╗███████╗
     ██║██╔══██╗██╔══██╗██║   ██║██║██╔════╝
     ██║███████║██████╔╝██║   ██║██║███████╗
     ██║██╔══██║██╔══██╗╚██╗ ██╔╝██║╚════██║
██╗  ██║██║  ██║██║  ██║ ╚████╔╝ ██║███████║
╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝  ╚═══╝  ╚═╝╚══════╝
"""


def clear_screen() -> None:
    print("\033[2J\033[H", end="", flush=True)


def print_header() -> None:
    print(BANNER)
    print("  " + "=" * 68)
    print("   JARVIS Dynamic Island Edition — CLI Companion")
    print("   Made by - Soumya shrichandani")
    print("  " + "=" * 68 + "\n")


def run_diagnostics() -> int:
    print("\n  [*] Running full JARVIS diagnostics...\n")
    failures = 0

    print(f"  [OS]      {platform.system()} {platform.release()} ({platform.machine()})")
    print(f"  [Python]  {sys.version.split()[0]} -> {sys.executable}")

    checks = [
        ("PyQt6", "PyQt6", "Dynamic Island GUI"),
        ("edge_tts", "edge-tts", "Edge-TTS neural voice"),
        ("miniaudio", "miniaudio", "Audio decoder"),
        ("sounddevice", "sounddevice", "Audio playback"),
        ("speech_recognition", "SpeechRecognition", "Speech-to-text"),
        ("pyaudio", "PyAudio", "Microphone capture"),
        ("numpy", "numpy", "DSP & math"),
        ("scipy", "scipy", "STT noise filter"),
        ("google.genai", "google-genai", "Gemini AI SDK"),
        ("requests", "requests", "HTTP client"),
        ("httpx", "httpx", "Async HTTP client"),
        ("bs4", "beautifulsoup4", "HTML parser"),
        ("ddgs", "ddgs", "Web search"),
        ("yt_dlp", "yt-dlp", "Media lookup"),
        ("psutil", "psutil", "Hardware telemetry"),
        ("send2trash", "Send2Trash", "Safe trash delete"),
        ("PIL", "Pillow", "Image processing"),
        ("cv2", "opencv-python", "Webcam / gesture"),
        ("mediapipe", "mediapipe", "Hand landmarks"),
        ("pyautogui", "pyautogui", "Desktop automation"),
        ("mss", "mss", "Screen capture"),
        ("pyperclip", "pyperclip", "Clipboard helpers"),
        ("fastapi", "fastapi", "Remote dashboard API"),
        ("uvicorn", "uvicorn", "Dashboard ASGI server"),
        ("websockets", "websockets", "Live WebSocket channel"),
    ]
    if sys.platform == "win32":
        checks.extend([
            ("comtypes", "comtypes", "Windows COM"),
            ("pycaw", "pycaw", "Windows volume control"),
            ("win32gui", "pywin32", "Windows native API"),
            ("pywinauto", "pywinauto", "Windows UI Automation"),
        ])

    for import_name, pip_pkg, desc in checks:
        try:
            __import__(import_name)
            print(f"  [OK]      {pip_pkg:<22} ({desc})")
        except Exception:
            failures += 1
            print(f"  [MISSING] {pip_pkg:<22} -> pip install {pip_pkg}")

    print("\n  [*] Live Hardware Telemetry:")
    try:
        from actions.system_telemetry import get_telemetry_snapshot
        snap = get_telemetry_snapshot()
        cpu = snap.get("cpu", {})
        mem = snap.get("memory", {})
        disk = snap.get("disk", {})
        print(f"      CPU:    {cpu.get('total_percent')}% ({cpu.get('physical_cores')}C / {cpu.get('logical_cores')}T)")
        print(f"      RAM:    {mem.get('used_gb')} GB / {mem.get('total_gb')} GB ({mem.get('percent')}%)")
        print(f"      Disk:   {disk.get('free_gb')} GB free / {disk.get('total_gb')} GB ({disk.get('path', '')})")
        gpu = snap.get("gpu")
        if gpu:
            print(f"      GPU:    {gpu.get('name')} ({gpu.get('load')}%)")
        else:
            print("      GPU:    No dedicated NVIDIA GPU telemetry available")
    except Exception as exc:
        failures += 1
        print(f"      Telemetry error: {exc}")

    print("\n  [*] Checking Action Registry:")
    try:
        from core.action_registry import GLOBAL_REGISTRY
        count = GLOBAL_REGISTRY.discover_all()
        print(f"      [OK] Registered {count} autonomous tools.")
    except Exception as exc:
        failures += 1
        print(f"      [ERROR] Registry failed: {exc}")

    if failures == 0:
        print("\n  [DONE] All diagnostics passed.\n")
    else:
        print(f"\n  [WARN] Diagnostics finished with {failures} missing/failing check(s).\n")
    return failures


def test_speech() -> None:
    print("\n  [*] Testing Edge-TTS Neural Voice...")
    from core.voice_engine import GLOBAL_VOICE
    try:
        GLOBAL_VOICE.speak("Hey, JARVIS Dynamic Island voice check is online and sounding crisp.")
        deadline = time.monotonic() + 15.0
        started = False
        while time.monotonic() < deadline:
            if GLOBAL_VOICE.is_speaking:
                started = True
            elif started:
                break
            time.sleep(0.1)
        print("  [DONE] Voice test finished.\n")
    finally:
        GLOBAL_VOICE.stop()


def launch_full_gui() -> None:
    main_py = Path(__file__).resolve().parent / "main.py"
    if not main_py.exists():
        print(f"\n  [ERROR] main.py not found at {main_py}\n")
        return
    print("\n  [*] Launching JARVIS Dynamic Island Edition...\n")
    subprocess.Popen([sys.executable, str(main_py)], cwd=str(main_py.parent))


def launch_mobile_bridge() -> None:
    from config import ensure_dashboard_token, load_config
    from core.engine import GLOBAL_ENGINE
    from dashboard.server import get_local_ip, start_dashboard_server

    cfg = (load_config().get("remote_dashboard") or {})
    host = str(cfg.get("host") or "127.0.0.1").strip()
    port = int(cfg.get("port", 8080) or 8080)
    threading.Thread(target=GLOBAL_ENGINE.start, daemon=True).start()
    _thread, ok, err = start_dashboard_server(host=host, port=port)
    if not ok:
        print(f"\n  [ERROR] Mobile Bridge failed to bind {host}:{port}: {err}\n")
        GLOBAL_ENGINE.stop()
        return

    token = ensure_dashboard_token()
    shown_host = "127.0.0.1" if host in ("127.0.0.1", "localhost", "::1") else get_local_ip()
    print(f"\n  [*] Mobile Bridge live at http://{shown_host}:{port}/?token={token}")
    print("  [*] Press Ctrl+C to stop.\n")
    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        print("\n  [*] Shutting down Mobile Bridge...")
        GLOBAL_ENGINE.stop()


def show_architecture() -> None:
    try:
        from gui.theme_engine import THEMES
        theme_count = len(THEMES)
    except Exception:
        theme_count = 10
    try:
        from core.action_registry import GLOBAL_REGISTRY
        tool_count = GLOBAL_REGISTRY.discover_all()
    except Exception:
        tool_count = 0

    print("\n  " + "=" * 66)
    print("   JARVIS Dynamic Island Edition — Live Architecture")
    print("  " + "=" * 66)
    print(f"   UI:        Standalone PyQt6 Morphing Dynamic Island ({theme_count} live themes)")
    print("   Voice:     Edge-TTS neural speech + 16kHz DSP Google/Gemini hybrid STT")
    print("   LLM:       Gemini fastest-first ladder + OpenAI/Groq/DeepSeek/Ollama/LM Studio")
    print(f"   Tools:     {tool_count} auto-discovered autonomous actions")
    print("   Gestures:  MediaPipe Hand Gesture controller (gesture_v3/)")
    print("   Bridge:    Token-authenticated FastAPI + WebSocket dashboard")
    print("   Created:   Soumya shrichandani")
    print("  " + "=" * 66 + "\n")


def main_menu() -> None:
    while True:
        clear_screen()
        print_header()
        print("  [1] Launch Dynamic Island GUI")
        print("  [2] Run Full System Diagnostics")
        print("  [3] Test Neural Voice (Edge-TTS)")
        print("  [4] Launch Headless Remote Bridge")
        print("  [5] View Live Architecture Summary")
        print("  [0] Exit\n")

        try:
            choice = input("  Select option [0-5]: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n  Goodbye!")
            break

        if choice == "1":
            launch_full_gui()
            break
        elif choice == "2":
            run_diagnostics()
        elif choice == "3":
            test_speech()
        elif choice == "4":
            launch_mobile_bridge()
        elif choice == "5":
            show_architecture()
        elif choice == "0":
            print("\n  Goodbye!")
            break
        else:
            print(f"\n  [!] Invalid option '{choice}'. Choose 0-5.")

        try:
            input("  Press Enter to continue...")
        except (EOFError, KeyboardInterrupt):
            print("\n  Goodbye!")
            break


if __name__ == "__main__":
    main_menu()
