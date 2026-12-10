"""
JARVIS - Memory Configuration Compatibility Layer
# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# =========================================================================================
"""

from __future__ import annotations

from config import load_config


def get_coding_provider() -> str:
    cfg = load_config().get("providers", {})
    prov = (cfg.get("llm_provider") or "").lower()
    if prov in ("openai", "groq", "deepseek", "ollama", "lm_studio"):
        return prov
    return ""


def get_sidecar_provider() -> str:
    return ""


def get_sidecar_first() -> bool:
    return False


def get_provider_config(provider_id: str) -> dict:
    cfg = load_config().get("providers", {})
    return {
        "api_key": cfg.get(f"{provider_id}_api_key", ""),
        "base_url": cfg.get(f"{provider_id}_base_url", ""),
        "model": cfg.get("default_model", ""),
    }


def get_plugin_config(name: str) -> dict:
    return load_config().get("plugins", {}).get(name, {})


def get_plugin_enabled(name: str, default: bool = True) -> bool:
    cfg = load_config().get("plugins", {}).get(name, {})
    return bool(cfg.get("enabled", default))


def get_brief_enabled() -> bool:
    return bool(load_config().get("system", {}).get("morning_brief_enabled", False))


def save_brief_enabled(enabled: bool) -> None:
    from config import set_value
    set_value("system", "morning_brief_enabled", bool(enabled))
