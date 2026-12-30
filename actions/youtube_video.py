#youtube_video.py
from __future__ import annotations

import os
import re
import subprocess
import webbrowser
from datetime import datetime
from pathlib import Path
from urllib.parse import quote_plus, urlparse

try:
    import requests
    _REQUESTS_OK = True
except ImportError:
    _REQUESTS_OK = False

try:
    from youtube_transcript_api import YouTubeTranscriptApi
    _TRANSCRIPT_OK = True
except ImportError:
    _TRANSCRIPT_OK = False

from config import get_desktop_dir, get_user_name, is_mac, is_windows
from core import safe_http

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

_YT_VIDEO_FILTER = "EgIQAQ%3D%3D"
_ALLOWED_YT_HOSTS = frozenset({
    "youtube.com", "www.youtube.com", "m.youtube.com",
    "music.youtube.com", "youtu.be", "www.youtu.be",
})


def _open_url(url: str) -> bool:
    if not safe_http.is_http_url(url):
        return False
    try:
        if is_windows():
            try:
                os.startfile(url)
                return True
            except Exception:
                return bool(webbrowser.open(url))
        return bool(webbrowser.open(url))
    except Exception as e:
        print(f"[YouTube] open_url failed: {e}")
        return False


def _scrape_first_video_url(query: str) -> str | None:
    if not _REQUESTS_OK:
        return None
    search_url = (
        f"https://www.youtube.com/results"
        f"?search_query={quote_plus(query)}"
        f"&sp={_YT_VIDEO_FILTER}"
    )
    try:
        r = requests.get(search_url, headers=HEADERS, timeout=10)
        html = r.text
        video_ids = re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"', html)
        seen = set()
        for vid in video_ids:
            if vid in seen:
                continue
            seen.add(vid)
            if f"/shorts/{vid}" in html:
                continue
            return f"https://www.youtube.com/watch?v={vid}"
    except Exception as e:
        print(f"[YouTube] scrape_first_video_url failed: {e}")
    return None


def _extract_video_id(url: str) -> str | None:
    match = re.search(
        r"(?:v=|/v/|youtu\.be/|/embed/|/shorts/)([A-Za-z0-9_-]{11})",
        str(url or ""),
    )
    return match.group(1) if match else None


def _is_valid_youtube_url(url: str) -> bool:
    raw = str(url or "").strip()
    if not safe_http.is_http_url(raw):
        return False
    host = (urlparse(raw).hostname or "").lower().rstrip(".")
    return host in _ALLOWED_YT_HOSTS


def _get_transcript(video_id: str) -> str | None:
    if not _TRANSCRIPT_OK:
        return None
    lang_priority = ["en", "hi", "de", "fr", "es", "it", "pt", "ru", "ja", "ko", "ar", "zh"]
    try:
        # Support youtube-transcript-api v1.x (instance API) and v0.x (classmethod API).
        api = YouTubeTranscriptApi()
        if hasattr(api, "list"):
            transcript_list = api.list(video_id)
        else:
            transcript_list = YouTubeTranscriptApi.list_transcripts(video_id)

        transcript = None
        try:
            transcript = transcript_list.find_manually_created_transcript(lang_priority)
        except Exception:
            pass
        if transcript is None:
            try:
                transcript = transcript_list.find_generated_transcript(lang_priority)
            except Exception:
                for t in transcript_list:
                    transcript = t
                    break
        if transcript is None:
            return None

        fetched = transcript.fetch()
        parts: list[str] = []
        for entry in fetched:
            if isinstance(entry, dict):
                txt = entry.get("text", "")
            else:
                txt = getattr(entry, "text", "")
            if txt:
                parts.append(str(txt))
        return " ".join(parts) or None
    except Exception as e:
        print(f"[YouTube] Transcript fetch failed: {e}")
        return None


def _summarize_with_gemini(transcript: str, video_url: str) -> str:
    from google.genai import types
    from core import gemini

    user = get_user_name()
    max_chars = 80000
    truncated = transcript[:max_chars] + ("..." if len(transcript) > max_chars else "")
    response = gemini.call(
        f"Please summarize this YouTube video transcript:\n\n{truncated}",
        tier=gemini.SMART,
        timeout_ms=60_000,
        config=types.GenerateContentConfig(
            system_instruction=(
                "You are JARVIS, a helpful AI assistant. "
                "Summarize YouTube video transcripts clearly and concisely. "
                "Structure: 1-sentence overview, then 3-5 key points. "
                "Be direct and friendly. Match the language of the transcript."
            )
        ),
    )
    if response is None:
        return f"I couldn't reach Gemini to summarize that transcript, {user}."
    return (response.text or "").strip()


def _save_summary(content: str, video_url: str) -> str:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"youtube_summary_{ts}.txt"
    desktop = get_desktop_dir()
    desktop.mkdir(parents=True, exist_ok=True)
    filepath = desktop / filename

    header = (
        f"JARVIS — YouTube Summary\n"
        f"{'─' * 50}\n"
        f"URL    : {video_url}\n"
        f"Date   : {datetime.now().strftime('%Y-%m-%d %H:%M')}\n"
        f"{'─' * 50}\n\n"
    )
    filepath.write_text(header + content, encoding="utf-8")

    try:
        if is_windows():
            subprocess.Popen(["notepad.exe", str(filepath)])
        elif is_mac():
            subprocess.Popen(["open", "-t", str(filepath)])
        else:
            subprocess.Popen(["xdg-open", str(filepath)])
    except Exception as e:
        print(f"[YouTube] Could not open text editor: {e}")

    return str(filepath)


def _scrape_video_info(video_id: str) -> dict:
    if not _REQUESTS_OK:
        return {}
    url = f"https://www.youtube.com/watch?v={video_id}"
    try:
        r = requests.get(url, headers=HEADERS, timeout=12)
        html = r.text
        info = {}
        for key, pattern in [
            ("title",    r'"title":\{"runs":\[\{"text":"([^"]+)"'),
            ("channel",  r'"ownerChannelName":"([^"]+)"'),
            ("views",    r'"viewCount":"(\d+)"'),
            ("duration", r'"lengthSeconds":"(\d+)"'),
            ("likes",    r'"label":"([0-9,]+ likes)"'),
        ]:
            match = re.search(pattern, html)
            if match:
                raw = match.group(1)
                if key == "views":
                    info[key] = f"{int(raw):,}"
                elif key == "duration":
                    secs = int(raw)
                    info[key] = f"{secs // 60}:{secs % 60:02d}"
                else:
                    info[key] = raw
        return info
    except Exception as e:
        print(f"[YouTube] Info scrape failed: {e}")
        return {}


def _scrape_trending(region: str = "US", max_results: int = 8) -> list[dict]:
    if not _REQUESTS_OK:
        return []
    safe_region = re.sub(r"[^A-Za-z]", "", str(region or "US")).upper()[:2] or "US"
    url = f"https://www.youtube.com/feed/trending?gl={safe_region}"
    try:
        r = requests.get(url, headers=HEADERS, timeout=12)
        html = r.text
        titles = re.findall(r'"title":\{"runs":\[\{"text":"([^"]+)"\}\]', html)
        channels = re.findall(r'"ownerText":\{"runs":\[\{"text":"([^"]+)"', html)
        results, seen = [], set()
        for i, title in enumerate(titles):
            if title in seen or len(title) < 5:
                continue
            seen.add(title)
            channel = channels[i] if i < len(channels) else "Unknown"
            results.append({"rank": len(results) + 1, "title": title, "channel": channel})
            if len(results) >= max_results:
                break
        return results
    except Exception as e:
        print(f"[YouTube] Trending scrape failed: {e}")
        return []


def _handle_play(parameters: dict, player) -> str:
    user = get_user_name()
    query = str(parameters.get("query") or "").strip()
    if not query:
        return f"Please tell me what you'd like to watch, {user}."

    if player:
        player.write_log(f"[YouTube] Searching: {query}")

    video_url = _scrape_first_video_url(query)
    if video_url:
        if _open_url(video_url):
            return f"Playing: {query}"
        return f"Failed to open browser for: {query}"

    fallback_url = (
        f"https://www.youtube.com/results"
        f"?search_query={quote_plus(query)}"
        f"&sp={_YT_VIDEO_FILTER}"
    )
    if _open_url(fallback_url):
        return f"Opened YouTube search for: {query} (manual selection required)"
    return f"Failed to open YouTube search for: {query}"


def _handle_summarize(parameters: dict, player, speak) -> str:
    user = get_user_name()
    if not _TRANSCRIPT_OK:
        return "youtube-transcript-api is not installed. Run: pip install youtube-transcript-api"

    url = str(parameters.get("url") or "").strip()
    if not url:
        return f"Please pass a YouTube video URL in 'url' to summarize, {user}."
    if not _is_valid_youtube_url(url):
        return f"That doesn't appear to be a valid YouTube URL, {user}."

    video_id = _extract_video_id(url)
    if not video_id:
        return f"Could not extract video ID from that URL, {user}."

    if player:
        player.write_log(f"[YouTube] Summarizing: {url}")
    if speak:
        speak("Fetching the transcript now. One moment.")

    transcript = _get_transcript(video_id)
    if not transcript:
        return f"I couldn't retrieve a transcript for that video, {user}."

    if speak:
        speak("Transcript retrieved. Generating summary now.")

    try:
        summary = _summarize_with_gemini(transcript, url)
    except Exception as e:
        return f"Summary generation failed: {e}"

    if speak:
        speak(summary)

    if parameters.get("save", False):
        saved_path = _save_summary(summary, url)
        return f"Summary complete and saved to Desktop: {saved_path}"

    return summary


def _handle_get_info(parameters: dict, player, speak) -> str:
    user = get_user_name()
    url = str(parameters.get("url") or "").strip()
    if not url or not _is_valid_youtube_url(url):
        return f"Please provide a valid YouTube URL in 'url', {user}."

    video_id = _extract_video_id(url)
    if not video_id:
        return f"Could not extract video ID, {user}."

    if player:
        player.write_log(f"[YouTube] Getting info: {url}")

    info = _scrape_video_info(video_id)
    if not info:
        return f"Could not retrieve video information, {user}."

    lines = [
        f"{key.capitalize()}: {info[key]}"
        for key in ("title", "channel", "views", "duration", "likes")
        if key in info
    ]
    result = "\n".join(lines)

    if speak:
        speak(f"Here's the video info. {result.replace(chr(10), '. ')}")

    return result


def _handle_trending(parameters: dict, player, speak) -> str:
    user = get_user_name()
    region = str(parameters.get("region") or "US").upper().strip()

    if player:
        player.write_log(f"[YouTube] Trending: {region}")

    trending = _scrape_trending(region=region, max_results=8)
    if not trending:
        return f"Could not fetch trending videos for region {region}, {user}."

    lines = [f"Top trending videos in {region}:"]
    lines += [f"{v['rank']}. {v['title']} — {v['channel']}" for v in trending]
    result = "\n".join(lines)

    if speak:
        top3 = trending[:3]
        spoken = "Here are the top trending videos. " + ". ".join(
            f"Number {v['rank']}: {v['title']} by {v['channel']}" for v in top3
        )
        speak(spoken)

    return result


_ACTION_MAP = {
    "play":      _handle_play,
    "summarize": _handle_summarize,
    "get_info":  _handle_get_info,
    "trending":  _handle_trending,
}


def youtube_video(
    parameters:     dict,
    response=None,
    player=None,
    session_memory=None,
    speak=None,
) -> str:
    params = parameters or {}
    action = str(params.get("action") or "play").lower().strip()

    if player:
        player.write_log(f"[YouTube] Action: {action}")
    print(f"[YouTube] Action: {action}  Params: {params}")

    handler = _ACTION_MAP.get(action)
    if handler is None:
        return (
            f"Unknown YouTube action: '{action}'. "
            "Available: play, summarize, get_info, trending."
        )

    try:
        if action == "play":
            return handler(params, player) or "Done."
        return handler(params, player, speak) or "Done."
    except Exception as e:
        print(f"[YouTube] Error in {action}: {e}")
        return f"YouTube {action} failed: {e}"


# ── Tool declaration (auto-discovered by core/action_registry.py) ─────────────
TOOL = {
    "name": "youtube_video",
    "description": "Controls YouTube. Use for: playing videos, summarizing a video's content, getting video info, or showing trending videos.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "play | summarize | get_info | trending (default: play)"
            },
            "query": {
                "type": "STRING",
                "description": "Search query for play action"
            },
            "save": {
                "type": "BOOLEAN",
                "description": "Save summary to Desktop text file (summarize only)"
            },
            "region": {
                "type": "STRING",
                "description": "Two-letter country code for trending e.g. US, IN, GB"
            },
            "url": {
                "type": "STRING",
                "description": "Video URL for summarize or get_info action"
            }
        },
        "required": []
    },
    "handler": youtube_video,
}
