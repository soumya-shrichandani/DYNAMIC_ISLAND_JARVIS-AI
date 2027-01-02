"""
JARVIS - Configuration Manager
Thread-safe, atomic, mtime-cached settings management with schema validation and persistence.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import copy
import json
import os
import platform
import secrets
import shutil
import sys
import threading
from pathlib import Path
from typing import Any, Dict

from core.atomic_io import write_json

CONFIG_DIR = Path(__file__).resolve().parent
CONFIG_FILE = CONFIG_DIR / "config.json"
EXAMPLE_FILE = CONFIG_DIR / "config.json.example"

_LOCK = threading.RLock()
_CACHE_MTIME_NS: int = -1
_CACHE_DATA: Dict[str, Any] | None = None

DEFAULT_CONFIG: Dict[str, Any] = {
    "system": {
        "assistant_name": "Jarvis",
        "user_name": "friend",
        "author": "Soumya shrichandani",
        "version": "2.0.0",
        "require_confirmations": False,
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
        "hide_thinking_blocks": True
    },
    "voice": {
        "tts_provider": "edgetts",
        "edge_voice": "en-US-AndrewNeural",
        "edge_rate": "+2%",
        "edge_pitch": "-1Hz",
        "rate": 165,
        "volume": 1.0,
        "stt_mode": "auto",
        "stt_language": "en-IN",
        "stt_gemini_fallback": True,
        "audio_input_device": "",
        "audio_output_device": "",
        "wake_word_enabled": True,
        "wake_word": "jarvis",
        "wake_timeout_seconds": 0.0
    },
    "ui": {
        "theme": "arc_cyan",
        "frameless": True
    },
    "remote_dashboard": {
        "enabled": True,
        "host": "127.0.0.1",
        "port": 8080,
        "auth_token": "",
        "allowed_origins": []
    },
    "notifications": {
        "enabled": True,
        "announce_on_startup": True,
        "live_toast_alerts": True,
        "live_voice_alerts": False,
        "privacy_hide_otp": True,
        "ignored_apps": ["Windows System", "NVIDIA", "Realtek", "Settings"],
        "allowed_apps": [],
        "poll_interval_seconds": 6.0
    },
    "routines": {
        "startup_briefing": False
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


def _merge_defaults(data: Dict[str, Any]) -> Dict[str, Any]:
    merged = copy.deepcopy(DEFAULT_CONFIG)
    for section, values in data.items():
        if isinstance(merged.get(section), dict):
            if isinstance(values, dict):
                merged[section].update(values)
            # Ignore corrupt non-dict overwrite of a dict section.
        else:
            merged[section] = values
    return merged


def ensure_dashboard_token() -> str:
    """Returns the remote dashboard auth token, generating a secure CSPRNG token if unset."""
    with _LOCK:
        cfg = load_config()
        dash = cfg.setdefault("remote_dashboard", {})
        token = str(dash.get("auth_token") or "").strip()
        if not token or token in ("jarvis-token", "jarvis-auth-token"):
            token = secrets.token_urlsafe(24)
            dash["auth_token"] = token
            save_config(cfg)
        return token


def load_config() -> Dict[str, Any]:
    global _CACHE_MTIME_NS, _CACHE_DATA
    with _LOCK:
        if not CONFIG_FILE.exists():
            return copy.deepcopy(DEFAULT_CONFIG)
        try:
            mtime_ns = CONFIG_FILE.stat().st_mtime_ns
            if _CACHE_DATA is not None and mtime_ns == _CACHE_MTIME_NS:
                return copy.deepcopy(_CACHE_DATA)
            raw = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("Top-level config JSON must be an object.")
            merged = _merge_defaults(raw)
            _CACHE_DATA = merged
            _CACHE_MTIME_NS = mtime_ns
            return copy.deepcopy(merged)
        except Exception as exc:
            print(f"[Config] Error loading config ({exc}); backing up and using defaults.")
            try:
                backup = CONFIG_FILE.with_suffix(".json.corrupt")
                if not backup.exists():
                    shutil.copy2(CONFIG_FILE, backup)
            except Exception:
                pass
            return copy.deepcopy(DEFAULT_CONFIG)


def save_config(cfg: Dict[str, Any]) -> None:
    global _CACHE_MTIME_NS, _CACHE_DATA
    with _LOCK:
        try:
            write_json(CONFIG_FILE, cfg, indent=4, private=True)
            _CACHE_DATA = _merge_defaults(cfg) if isinstance(cfg, dict) else copy.deepcopy(DEFAULT_CONFIG)
            try:
                _CACHE_MTIME_NS = CONFIG_FILE.stat().st_mtime_ns
            except OSError:
                _CACHE_MTIME_NS = -1
        except Exception as exc:
            print(f"[Config] Error saving config: {exc}")


def get_user_name() -> str:
    """Returns the user's configured display name without mangling mixed-case surnames."""
    name = str(load_config().get("system", {}).get("user_name", "")).strip()
    if not name:
        return "friend"
    return name.title() if name.islower() and " " not in name else name


def get_first_name() -> str:
    """Returns a casual first name for warm conversational replies."""
    full = get_user_name()
    return full.split()[0] if full else "friend"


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


def get_value(section: str, key: str, fallback: Any = None) -> Any:
    cfg = load_config()
    sec = cfg.get(section)
    if not isinstance(sec, dict):
        return fallback
    return sec.get(key, fallback)


def set_value(section: str, key: str, value: Any) -> None:
    with _LOCK:
        cfg = load_config()
        if section not in cfg or not isinstance(cfg[section], dict):
            cfg[section] = {}
        cfg[section][key] = value
        save_config(cfg)


def update_section(section: str, updates: Dict[str, Any]) -> None:
    """Merges updates into a top-level configuration section cleanly under lock."""
    with _LOCK:
        cfg = load_config()
        if section not in cfg or not isinstance(cfg[section], dict):
            cfg[section] = {}
        if isinstance(updates, dict):
            cfg[section].update(updates)
        save_config(cfg)


def get_os() -> str:
    s = platform.system()
    if s == "Windows":
        return "windows"
    if s == "Darwin":
        return "mac"
    if s == "Linux":
        return "linux"
    return s.lower()


def is_windows() -> bool:
    return get_os() == "windows"


def is_mac() -> bool:
    return get_os() == "mac"


def is_linux() -> bool:
    return get_os() == "linux"
