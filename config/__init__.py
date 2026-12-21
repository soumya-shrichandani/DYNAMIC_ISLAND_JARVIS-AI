"""
JARVIS - Configuration Manager
Centralized settings management with automatic schema validation and persistence.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# =========================================================================================
"""

from __future__ import annotations

import copy
import json
import os
import platform
import sys
from pathlib import Path
from typing import Any, Dict

CONFIG_DIR = Path(__file__).resolve().parent
CONFIG_FILE = CONFIG_DIR / "config.json"
EXAMPLE_FILE = CONFIG_DIR / "config.json.example"

DEFAULT_CONFIG: Dict[str, Any] = {
    "system": {
        "assistant_name": "Jarvis",
        "user_name": "Tony Stark",
        "author": "Soumya shrichandani",
        "auto_start": False,
        "quiet_hours_enabled": False,
        "quiet_hours_start": "23:00",
        "quiet_hours_end": "07:00",
        "log_level": "INFO"
    },
    "providers": {
        "llm_provider": "gemini",
        "gemini_api_key": "",
        "openai_api_key": "",
        "anthropic_api_key": "",
        "deepseek_api_key": "",
        "groq_api_key": "",
        "ollama_base_url": "http://localhost:11434/v1",
        "lm_studio_base_url": "http://localhost:1234/v1",
        "default_model": "gemini-flash-lite-latest",
        "temperature": 0.7,
        "stream_response": True,
        "hide_thinking_blocks": True
    },
    "voice": {
        "tts_provider": "edgetts",
        "edge_voice": "en-US-AndrewNeural",
        "edge_rate": "+2%",
        "edge_pitch": "-1Hz",
        "rate": 165,
        "volume": 1.0,
        "audio_input_device": "",
        "audio_output_device": "",
        "push_to_talk_key": "ctrl+space",
        "push_to_talk_enabled": False,
        "wake_word_enabled": True,
        "wake_word": "jarvis",
        "wake_timeout_seconds": 120.0
    },
    "ui": {
        "theme": "arc_cyan",
        "window_opacity": 0.96,
        "blur_background": True,
        "frameless": True,
        "fps_limit": 60,
        "ui_scale": 1.0,
        "show_3d_reactor": True,
        "show_telemetry_hud": True
    },
    "remote_dashboard": {
        "enabled": True,
        "host": "0.0.0.0",
        "port": 8080,
        "auth_token": "jarvis-token",
        "require_pairing": False
    },
    "notifications": {
        "enabled": True,
        "announce_on_startup": True,
        "live_toast_alerts": True,
        "live_voice_alerts": False,
        "privacy_hide_otp": True,
        "confirm_before_reply": True,
        "ignored_apps": ["Windows System", "NVIDIA", "Realtek", "Settings"],
        "allowed_apps": [],
        "poll_interval_seconds": 6.0
    },
    "island": {
        "setup_completed": False,
        "opacity": 0.94,
        "size_preset": "normal",
        "border_glow": True,
        "show_clock": True,
        "show_waveform": True,
        "detect_volume": True,
        "detect_battery": True,
        "detect_clipboard": True,
        "top_margin": 10
    }
}


def load_config() -> Dict[str, Any]:
    if not CONFIG_FILE.exists():
        save_config(DEFAULT_CONFIG)
        return copy.deepcopy(DEFAULT_CONFIG)
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        merged = copy.deepcopy(DEFAULT_CONFIG)
        for section, values in data.items():
            if isinstance(values, dict) and section in merged:
                merged[section].update(values)
            else:
                merged[section] = values
        return merged
    except Exception as exc:
        print(f"[Config] Error loading config: {exc}, using defaults")
        return copy.deepcopy(DEFAULT_CONFIG)


def get_user_name() -> str:
    """Returns the user's configured display name."""
    name = str(load_config().get("system", {}).get("user_name", "")).strip()
    if not name:
        return "friend"
    return name.title() if name.islower() else name


def get_first_name() -> str:
    """Returns a casual first name for warm conversational replies."""
    full = get_user_name()
    first = full.split()[0] if full else "friend"
    return first


def get_desktop_dir() -> Path:
    """Returns the real user Desktop path (handles Windows OneDrive redirection)."""
    if sys.platform == "win32":
        try:
            import winreg
            sub_key = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, sub_key) as key:
                val, _ = winreg.QueryValueEx(key, "Desktop")
                resolved = Path(os.path.expandvars(val))
                if resolved.exists():
                    return resolved
        except Exception:
            pass
        od = Path(os.path.expandvars(r"%USERPROFILE%\OneDrive\Desktop"))
        if od.exists():
            return od
    elif sys.platform.startswith("linux"):
        xdg = os.environ.get("XDG_DESKTOP_DIR", "")
        if xdg and Path(xdg).exists():
            return Path(xdg)
    return Path.home() / "Desktop"


def save_config(cfg: Dict[str, Any]) -> None:
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(json.dumps(cfg, indent=4, ensure_ascii=False), encoding="utf-8")
    except Exception as exc:
        print(f"[Config] Error saving config: {exc}")


def get_config() -> Dict[str, Any]:
    return load_config()


def get_value(section: str, key: str, fallback: Any = None) -> Any:
    cfg = load_config()
    return cfg.get(section, {}).get(key, fallback)


def set_value(section: str, key: str, value: Any) -> None:
    cfg = load_config()
    if section not in cfg or not isinstance(cfg[section], dict):
        cfg[section] = {}
    cfg[section][key] = value
    save_config(cfg)


def update_section(section: str, updates: Dict[str, Any]) -> None:
    """Merges updates into a top-level configuration section cleanly."""
    cfg = load_config()
    if section not in cfg or not isinstance(cfg[section], dict):
        cfg[section] = {}
    cfg[section].update(updates)
    save_config(cfg)


# ── OS Platform Helpers ──────────────────────────────────────────────────────────
def get_os() -> str:
    s = platform.system()
    if s == "Windows":
        return "windows"
    elif s == "Darwin":
        return "mac"
    return "linux"

def is_windows() -> bool: return get_os() == "windows"
def is_mac()     -> bool: return get_os() == "mac"
def is_linux()   -> bool: return get_os() == "linux"
