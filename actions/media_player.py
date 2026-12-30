"""
JARVIS - Acoustic & Video Media Synthesizer
Instant YouTube video/song resolution & auto-play + local media file playback.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import html as _html
import os
import platform
import re
import subprocess
import webbrowser
from pathlib import Path
from urllib.parse import quote_plus

import requests

from config import get_user_name
from core import safe_http
from core.action_registry import ToolExecutionResult

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

_MEDIA_EXTS = frozenset({
    ".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma", ".opus",
    ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm", ".m4v", ".flv", ".3gp",
})


def _resolve_first_youtube_video(query: str) -> tuple[str | None, str | None]:
    """Scrapes YouTube search HTML for the top non-Shorts video URL and real title."""
    search_url = f"https://www.youtube.com/results?search_query={quote_plus(query)}&sp=EgIQAQ%3D%3D"
    try:
        resp = requests.get(search_url, headers=_HEADERS, timeout=6)
        if resp.status_code != 200:
            return None, None
        page = resp.text
        seen: set[str] = set()
        for m in re.finditer(r'"videoId":"([A-Za-z0-9_-]{11})"', page):
            vid = m.group(1)
            if vid in seen:
                continue
            seen.add(vid)
            if f"/shorts/{vid}" in page:
                continue
            # Extract nearby title if present in the same renderer chunk.
            snippet = page[m.end(): m.end() + 800]
            tm = re.search(r'"title":\{"runs":\[\{"text":"([^"]+)"', snippet)
            title = _html.unescape(tm.group(1)) if tm else query
            return f"https://www.youtube.com/watch?v={vid}&autoplay=1", title
    except Exception as exc:
        print(f"[MediaPlayer] Fast YouTube scrape failed: {exc}")
    return None, None


def play_youtube_stream(query: str) -> ToolExecutionResult:
    """Resolves the top YouTube video/song and opens it directly to play."""
    user = get_user_name()
    clean_query = re.sub(r"\s+on\s+youtube$", "", str(query or "").strip(), flags=re.IGNORECASE).strip()
    if not clean_query:
        return ToolExecutionResult(status="failed", message="Tell me which song or video to play.")

    url, title = _resolve_first_youtube_video(clean_query)
    if url and safe_http.is_http_url(url):
        if not webbrowser.open(url):
            return ToolExecutionResult(status="failed", message=f"Could not open browser for '{title or clean_query}'.")
        return ToolExecutionResult(
            status="done",
            message=f"Playing '{title or clean_query}' on YouTube, {user}.",
            data={"title": title or clean_query, "url": url},
        )

    try:
        import yt_dlp
        ydl_opts = {
            "format": "best",
            "noplaylist": True,
            "quiet": True,
            "default_search": "ytsearch1:",
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(clean_query, download=False)
            if info and info.get("entries"):
                entry = info["entries"][0]
                yt_url = str(entry.get("webpage_url") or entry.get("url") or "").strip()
                yt_title = str(entry.get("title") or clean_query)
                if yt_url and safe_http.is_http_url(yt_url):
                    if not webbrowser.open(yt_url):
                        return ToolExecutionResult(status="failed", message=f"Could not open browser for '{yt_title}'.")
                    return ToolExecutionResult(
                        status="done",
                        message=f"Playing '{yt_title}' on YouTube, {user}.",
                        data={"title": yt_title, "url": yt_url},
                    )
    except Exception:
        pass

    search_url = f"https://www.youtube.com/results?search_query={quote_plus(clean_query)}"
    if not webbrowser.open(search_url):
        return ToolExecutionResult(status="failed", message=f"Could not open YouTube search for '{clean_query}'.")
    return ToolExecutionResult(
        status="unverified",
        message=f"Couldn't auto-resolve the direct stream, so I opened YouTube search for '{clean_query}', {user}.",
    )


# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================


def media_player(action: str = "youtube", query: str = "", file_path: str = "") -> ToolExecutionResult:
    """Controls media playback. action: 'youtube', 'play_file'."""
    act = str(action or "youtube").lower().strip()
    user = get_user_name()

    if act in ("youtube", "video", "music", "song", "play"):
        return play_youtube_stream(str(query or ""))

    if act == "play_file":
        raw_fp = str(file_path or "").strip()
        if not raw_fp:
            return ToolExecutionResult(status="failed", message="No media file path provided.")
        p = Path(raw_fp).expanduser().resolve()
        if not p.is_file():
            return ToolExecutionResult(status="failed", message=f"Media file not found: {raw_fp}")
        if p.suffix.lower() not in _MEDIA_EXTS:
            return ToolExecutionResult(status="failed", message=f"Unsupported media file type: '{p.suffix or 'unknown'}'.")
        try:
            sys_name = platform.system()
            if sys_name == "Windows":
                os.startfile(str(p))
            elif sys_name == "Darwin":
                subprocess.Popen(["open", str(p)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                subprocess.Popen(["xdg-open", str(p)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return ToolExecutionResult(status="done", message=f"Opening {p.name}, {user}.", data={"path": str(p)})
        except Exception as exc:
            return ToolExecutionResult(status="failed", message=f"Could not open media file '{p.name}': {exc}")

    return ToolExecutionResult(status="failed", message=f"Unknown media action: '{action}'")


TOOL_DEFINITION = {
    "name": "media_player",
    "description": "Directly plays YouTube songs/videos (auto-opens the top matching video) or opens local media files.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "Media action: 'youtube' or 'play_file'"
            },
            "query": {
                "type": "STRING",
                "description": "Song title or video search keywords when action is 'youtube'"
            },
            "file_path": {
                "type": "STRING",
                "description": "Local media path when action is 'play_file'"
            }
        },
        "required": ["action"]
    },
    "handler": media_player
}
