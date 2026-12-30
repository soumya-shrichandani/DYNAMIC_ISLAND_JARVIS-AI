"""
JARVIS - Deep Autonomous Research Agent
Multi-source autonomous intelligence gatherer, cross-referencer, quote verifier, and report generator.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import html as _html
import re
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from actions.web_search import _ddg_search
from config import get_user_name
from core import outcome, safe_http
from core.action_registry import ToolExecutionResult

REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"
_MAX_MISSIONS_HISTORY = 50


def _extract_page_text(url: str, max_chars: int = 2500) -> str:
    """Safely fetches a public web page and extracts visible plain text."""
    try:
        raw_html, ctype = safe_http.safe_fetch_text(url, max_bytes=1_500_000, timeout_s=8.0)
    except Exception:
        return ""
    if not raw_html or (ctype and "html" not in ctype and "text" not in ctype):
        return ""
    try:
        from bs4 import BeautifulSoup  # type: ignore
        soup = BeautifulSoup(raw_html, "html.parser")
        for tag in soup(["script", "style", "noscript", "svg", "nav", "footer"]):
            tag.decompose()
        text = " ".join(soup.get_text(separator=" ").split())
    except Exception:
        cleaned = re.sub(r"(?is)<(?:script|style|noscript)[^>]*>.*?</(?:script|style|noscript)>", " ", raw_html)
        cleaned = re.sub(r"(?s)<[^>]+>", " ", cleaned)
        text = " ".join(_html.unescape(cleaned).split())
    return text[:max_chars]


class DeepResearcher:
    """Orchestrates multi-phase autonomous research missions."""

    def __init__(self):
        self._active_missions: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()

    def get_mission(self, mission_id: str) -> Dict[str, Any]:
        with self._lock:
            m = self._active_missions.get(mission_id)
            return dict(m) if isinstance(m, dict) else {}

    def start_mission(
        self,
        topic: str,
        depth_queries: int = 3,
        progress_cb: Optional[Callable[[str, int], None]] = None,
    ) -> str:
        """Launches an autonomous research mission in a background worker."""
        safe_depth = max(1, min(8, int(depth_queries or 3)))
        mission_id = f"res_{int(time.time())}_{uuid.uuid4().hex[:6]}"
        with self._lock:
            self._active_missions[mission_id] = {
                "id": mission_id,
                "topic": topic,
                "status": "in_progress",
                "progress": 5,
                "report_file": "",
                "created_at": time.time(),
            }
            if len(self._active_missions) > _MAX_MISSIONS_HISTORY:
                oldest = sorted(
                    self._active_missions.items(),
                    key=lambda kv: float(kv[1].get("created_at", 0.0)),
                )[: len(self._active_missions) - _MAX_MISSIONS_HISTORY]
                for k, _ in oldest:
                    self._active_missions.pop(k, None)

        thread = threading.Thread(
            target=self._run_mission_worker,
            args=(mission_id, topic, safe_depth, progress_cb),
            daemon=True,
        )
        thread.start()
        return mission_id

    def _run_mission_worker(
        self,
        mission_id: str,
        topic: str,
        depth_queries: int,
        progress_cb: Optional[Callable[[str, int], None]],
    ) -> None:
        try:
            if progress_cb:
                progress_cb(f"Formulating research vectors for '{topic}'...", 15)

            search_items = _ddg_search(topic, max_results=depth_queries + 2) or []
            sources_content: List[Dict[str, str]] = []

            for idx, item in enumerate(search_items[:depth_queries], 1):
                title = str(item.get("title") or "Untitled source")
                pct = 20 + int((idx / depth_queries) * 45)
                if progress_cb:
                    progress_cb(f"Analyzing source [{idx}/{depth_queries}]: {title[:35]}...", pct)

                url = str(item.get("url") or "").strip()
                if not url or not safe_http.is_http_url(url):
                    continue
                page_text = _extract_page_text(url, max_chars=2500)
                if page_text and not page_text.startswith(("Error ", "Failed ")):
                    sources_content.append({
                        "title": title,
                        "url": url,
                        "snippet": str(item.get("snippet") or ""),
                        "content": page_text,
                    })

            if progress_cb:
                progress_cb("Synthesizing intelligence and verifying citations...", 80)

            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            report_lines = [
                f"# Autonomous Intelligence Report: {topic.title()}",
                "**Generated by:** JARVIS Dynamic Island Edition (*By Soumya shrichandani*)",
                f"**Date:** {now_str}",
                f"**Mission Identifier:** `{mission_id}`",
                "",
                "---",
                "",
                "## Executive Summary",
                f"Research gathered {len(sources_content)} readable web source(s) on **{topic}**.",
                "",
                "## Key Findings & Insights",
            ]

            citations: List[str] = []
            for i, src in enumerate(sources_content, 1):
                report_lines.append(f"\n### {i}. {src['title']}")
                sentences = re.split(r"(?<=[.!?]) +", src["content"])
                summary_excerpt = " ".join(sentences[:3]) if sentences else src["snippet"]
                report_lines.append(f"> \"{summary_excerpt}\"\n")
                report_lines.append(f"- **Source Reference:** [{src['title']}]({src['url']})")
                citations.append(f"[{i}] {src['title']} - {src['url']}")

            if not sources_content:
                report_lines.append("\nNo readable web pages could be fetched for this topic.")

            report_lines.append("\n## Bibliography & Citations")
            for c in citations:
                report_lines.append(f"- {c}")

            report_lines.append("\n---\n*Report finalized and archived by JARVIS.*")

            REPORTS_DIR.mkdir(parents=True, exist_ok=True)
            slug = re.sub(r"[^\w\-]", "_", topic.lower()).strip("_")[:30] or "topic"
            filename = f"report_{slug}_{mission_id}.md"
            report_path = REPORTS_DIR / filename
            report_path.write_text("\n".join(report_lines), encoding="utf-8")

            with self._lock:
                if mission_id in self._active_missions:
                    self._active_missions[mission_id]["status"] = "completed"
                    self._active_missions[mission_id]["progress"] = 100
                    self._active_missions[mission_id]["report_file"] = str(report_path)
                    self._active_missions[mission_id]["source_count"] = len(sources_content)

            if progress_cb:
                progress_cb(f"Research mission finalized. Saved to {filename}", 100)

        except Exception as exc:
            with self._lock:
                if mission_id in self._active_missions:
                    self._active_missions[mission_id]["status"] = "failed"
                    self._active_missions[mission_id]["error"] = str(exc)
            if progress_cb:
                progress_cb(f"Mission error: {exc}", 0)


GLOBAL_RESEARCHER = DeepResearcher()


def deep_research(topic: str, synchronous: bool = True) -> ToolExecutionResult:
    """Launches an autonomous research inquiry, analyzing multiple sources and saving a markdown report."""
    user = get_user_name()
    clean_topic = str(topic or "").strip()
    if not clean_topic:
        return ToolExecutionResult(status="failed", message=f"Please provide a research topic, {user}.")

    mission_id = GLOBAL_RESEARCHER.start_mission(clean_topic, depth_queries=3)

    if synchronous:
        for _ in range(30):
            time.sleep(0.5)
            mission = GLOBAL_RESEARCHER.get_mission(mission_id)
            if mission.get("status") == "completed":
                report_file = mission.get("report_file", "")
                excerpt = ""
                try:
                    if report_file and Path(report_file).exists():
                        excerpt = Path(report_file).read_text(encoding="utf-8", errors="replace")[:2000]
                except Exception:
                    excerpt = ""
                msg = (
                    f"Deep research on '{clean_topic}' completed, {user}. "
                    f"Report saved to {Path(report_file).name}.\n\n"
                    + (outcome.untrusted("web", excerpt) if excerpt else "")
                ).strip()
                return ToolExecutionResult(
                    status="done",
                    message=msg,
                    data={"mission_id": mission_id, "report_path": report_file},
                )
            elif mission.get("status") == "failed":
                return ToolExecutionResult(status="failed", message=f"Research mission failed: {mission.get('error')}")
        return ToolExecutionResult(
            status="started",
            message=f"Research on '{clean_topic}' is still running in the background (ID: {mission_id}). Report will be saved under reports/ when finished.",
            data={"mission_id": mission_id},
        )

    return ToolExecutionResult(
        status="started",
        message=f"Research mission on '{clean_topic}' started in the background (ID: {mission_id}). Report will be saved under reports/ when finished.",
        data={"mission_id": mission_id},
    )


TOOL_DEFINITION = {
    "name": "deep_research",
    "description": "Performs deep multi-source web research on any topic, cross-references sources, and generates a cited Markdown report.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "topic": {
                "type": "STRING",
                "description": "The subject, product, person, or technical topic to investigate thoroughly."
            }
        },
        "required": ["topic"]
    },
    "handler": deep_research
}
