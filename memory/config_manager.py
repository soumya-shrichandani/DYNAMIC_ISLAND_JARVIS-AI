"""
JARVIS - Memory Configuration Compatibility Layer

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

from config import load_config

_PROVIDER_DEFAULT_MODELS = {
    "gemini": "gemini-flash-lite-latest",
    "openai": "gpt-4o-mini",
    "groq": "llama-3.3-70b-versatile",
    "deepseek": "deepseek-chat",
    "anthropic": "claude-3-5-sonnet-latest",
    "ollama": "qwen2.5:7b",
    "lm_studio": "local-model",
}


def get_coding_provider() -> str:
    cfg = load_config().get("providers") or {}
    prov = str(cfg.get("llm_provider") or "").lower()
    if prov in ("openai", "groq", "deepseek", "ollama", "lm_studio"):
        return prov
    return ""


def get_provider_config(provider_id: str) -> dict:
    cfg = load_config().get("providers") or {}
    pid = str(provider_id or "").lower()
    active = str(cfg.get("llm_provider") or "").lower()
    model = cfg.get("default_model") if pid == active and cfg.get("default_model") else _PROVIDER_DEFAULT_MODELS.get(pid, "")
    return {
        "api_key": cfg.get(f"{pid}_api_key", ""),
        "base_url": cfg.get(f"{pid}_base_url", ""),
        "model": model,
    }


def get_plugin_config(name: str) -> dict:
    plugins = load_config().get("plugins")
    if not isinstance(plugins, dict):
        return {}
    entry = plugins.get(name)
    return entry if isinstance(entry, dict) else {}


def get_plugin_enabled(name: str, default: bool = True) -> bool:
    return bool(get_plugin_config(name).get("enabled", default))


def get_brief_enabled() -> bool:
    """Returns whether the spoken world-news/morning briefing runs automatically at startup."""
    routines_cfg = load_config().get("routines") or {}
    return bool(routines_cfg.get("startup_briefing", False))


def save_brief_enabled(enabled: bool) -> None:
    """Persists whether the startup morning/news briefing runs automatically."""
    from config import update_section
    update_section("routines", {"startup_briefing": bool(enabled)})
