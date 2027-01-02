"""
JARVIS - Web Image & Structure Popup Tool (Zero API Key, Zero Disk Downloads)
Finds images from the web via DDGS and streams image bytes strictly into RAM for instant
display inside the floating JARVIS Glass ImagePopup widget.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from config import get_user_name
from core.action_registry import ToolExecutionResult
from core.safe_http import safe_fetch

_MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB in-RAM safety cap
_SKIP_EXTS = (".svg", ".ico", ".tiff", ".tif")


def _looks_like_image(data: bytes, ctype: str) -> bool:
    """Checks Content-Type or magic header bytes to confirm decodable raster image data."""
    if not data or len(data) < 16:
        return False
    low_ct = (ctype or "").lower()
    if low_ct.startswith("image/") and "svg" not in low_ct:
        return True
    # Magic-byte sniffing for CDNs with missing/generic Content-Type
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return True
    if data[:3] == b"\xff\xd8\xff":
        return True
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return True
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return True
    if data[:2] == b"BM":
        return True
    return False


def _domain_label(url: str) -> str:
    try:
        host = (urlparse(url).hostname or "").lower()
        return host.removeprefix("www.") or "web"
    except Exception:
        return "web"


def fetch_image_candidates(query: str, max_results: int = 8) -> List[Dict[str, str]]:
    """Returns deduplicated public raster image URL candidates (zero API key required)."""
    clean_q = str(query or "").strip()
    if not clean_q:
        return []
    try:
        from ddgs import DDGS
    except ImportError:
        return []

    seen: set[str] = set()
    out: List[Dict[str, str]] = []
    try:
        with DDGS() as ddgs:
            results = list(ddgs.images(clean_q, max_results=max(4, min(14, int(max_results))), safesearch="moderate"))
    except Exception as exc:
        print(f"[ImagePopup] Image search error: {exc}")
        return []

    for item in results:
        if not isinstance(item, dict):
            continue
        url = str(item.get("image") or "").strip()
        if not url or not url.startswith(("http://", "https://")) or url in seen:
            continue
        low_path = urlparse(url).path.lower()
        if any(low_path.endswith(ext) for ext in _SKIP_EXTS):
            continue
        seen.add(url)
        out.append({
            "url": url,
            "title": str(item.get("title") or clean_q).strip()[:80],
            "source": _domain_label(url),
        })
    return out


def stream_image_bytes(url: str, timeout_s: float = 8.0) -> Tuple[Optional[bytes], str]:
    """Streams image bytes straight into RAM via SSRF-safe HTTP (zero disk writes)."""
    try:
        data, ctype, _final_url = safe_fetch(
            url,
            max_bytes=_MAX_IMAGE_BYTES,
            timeout_s=timeout_s,
            max_redirects=4,
            headers={"Accept": "image/avif,image/webp,image/png,image/jpeg,image/*;q=0.8"},
        )
        if _looks_like_image(data, ctype):
            return data, ""
        return None, f"not a supported raster image ({ctype or 'unknown'})"
    except Exception as exc:
        return None, str(exc)


def show_image(query: str = "", **kwargs: Any) -> ToolExecutionResult:
    """
    Searches the web for any photo, diagram, or molecular structure (no API key)
    and streams it directly into memory inside the floating JARVIS ImagePopup card.
    """
    user = get_user_name()
    clean_q = str(query or kwargs.get("subject") or kwargs.get("name") or "").strip()
    if not clean_q:
        return ToolExecutionResult(status="failed", message="Tell me what image or structure you want me to show.")

    candidates = fetch_image_candidates(clean_q, max_results=10)
    if not candidates:
        return ToolExecutionResult(
            status="failed",
            message=f"Couldn't find any web images for '{clean_q}' right now, {user}. Check your internet connection and try again.",
        )

    chosen_bytes: Optional[bytes] = None
    chosen_idx = 0
    last_err = ""
    for idx, cand in enumerate(candidates[:6]):
        data, err = stream_image_bytes(cand["url"], timeout_s=7.0)
        if data:
            chosen_bytes = data
            chosen_idx = idx
            break
        last_err = err

    if not chosen_bytes:
        return ToolExecutionResult(
            status="failed",
            message=f"Found links for '{clean_q}' but couldn't stream any image ({last_err or 'blocked by host'}), {user}.",
        )

    from core.engine import GLOBAL_ENGINE
    shown = GLOBAL_ENGINE.request_image(
        title=clean_q,
        image_bytes=chosen_bytes,
        candidates=candidates,
        start_idx=chosen_idx,
    )
    src_host = candidates[chosen_idx]["source"]
    if shown:
        return ToolExecutionResult(
            status="done",
            message=f"Popped up '{clean_q}' right on your screen (from {src_host}), {user}. Use the arrows to browse more or press Esc to close.",
            data={"query": clean_q, "source": src_host, "count": len(candidates), "saved_to_disk": False},
        )
    return ToolExecutionResult(
        status="unverified",
        message=f"Fetched '{clean_q}' from {src_host} in memory, though the popup window isn't attached.",
        data={"query": clean_q, "source": src_host, "count": len(candidates), "saved_to_disk": False},
    )


TOOL_DEFINITION = {
    "name": "show_image",
    "description": (
        "Searches the web (no API key, no file downloads) and displays any photo, picture, celebrity, car, place, "
        "diagram, or exact molecular/chemistry structure (e.g. 'XeO2F2 molecular structure', 'Taj Mahal', 'Iron Man', "
        "'human heart diagram') inside a floating JARVIS-style popup card right on screen."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "query": {
                "type": "STRING",
                "description": (
                    "Clear descriptive image search query (e.g. 'XeO2F2 molecular structure VSEPR', "
                    "'Taj Mahal sunset photo', 'Bugatti Chiron', 'human heart labeled diagram')."
                ),
            }
        },
        "required": ["query"],
    },
    "handler": show_image,
}

TOOL = TOOL_DEFINITION
