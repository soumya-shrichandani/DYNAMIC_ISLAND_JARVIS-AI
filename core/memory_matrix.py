"""
JARVIS - Persistent Neural Memory Matrix
Thread-safe, atomic long-term knowledge storage, episodic memory, preferences, and context.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import copy
import re
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from core.atomic_io import read_json, write_json

MEMORY_DIR = Path(__file__).resolve().parent.parent / "config"
MEMORY_FILE = MEMORY_DIR / "memory_matrix.json"
_MAX_FACTS = 200
_MAX_SESSIONS = 25
_STOPWORDS = frozenset({
    "a", "an", "the", "is", "are", "was", "were", "am", "be", "to", "of", "in", "on",
    "at", "for", "with", "my", "your", "our", "his", "her", "me", "you", "it", "this",
    "that", "what", "who", "when", "where", "how", "do", "does", "did", "i", "and", "or",
    "about", "remember", "tell", "know", "ka", "ki", "ke", "hai", "mera", "meri", "mere",
})


class MemoryMatrix:
    """Manages persistent facts, personal user preferences, and cross-session context."""

    def __init__(self):
        self._lock = threading.RLock()
        self._data: Dict[str, Any] = {
            "identity": {
                "assistant_name": "Jarvis",
                "developer": "Soumya Shrichandani",
                "creator": "Soumya Shrichandani",
                "relationship": "Soumya Shrichandani is my developer dad who created and engineered me."
            },
            "preferences": {
                "preferred_editor": "VS Code",
                "default_browser": "Brave",
                "theme_preference": "Cyber Arc Cyan"
            },
            "projects": {
                "jarvis": "JARVIS Dynamic Island AI Desktop Assistant",
                "hand_gesture": "AI Hand Gesture Workstation with MediaPipe"
            },
            "user_facts": [
                {"id": 1, "fact": "Soumya Shrichandani is my creator and developer dad.", "category": "identity", "created_at": time.time()},
                {"id": 2, "fact": "Project is JARVIS Dynamic Island Edition engineered by Soumya Shrichandani.", "category": "system", "created_at": time.time()}
            ],
            "recent_sessions": []
        }
        self._next_fact_id = 3
        self.load()

    def load(self) -> None:
        """Loads memory state from disk with schema validation."""
        with self._lock:
            loaded = read_json(MEMORY_FILE, default=None)
            if not isinstance(loaded, dict):
                return
            for k, v in loaded.items():
                if k in ("user_facts", "recent_sessions"):
                    if isinstance(v, list):
                        self._data[k] = [item for item in v if isinstance(item, dict)]
                elif k in ("identity", "preferences", "projects"):
                    if isinstance(v, dict):
                        self._data[k] = dict(v)
                else:
                    self._data[k] = v
            ids = [int(item.get("id", 0)) for item in self._data.get("user_facts", []) if str(item.get("id", "")).isdigit()]
            self._next_fact_id = max(max(ids, default=0) + 1, self._next_fact_id)

    def save(self) -> None:
        """Persists current memory matrix state atomically to disk."""
        with self._lock:
            try:
                write_json(MEMORY_FILE, self._data, indent=2, private=True)
            except Exception as exc:
                print(f"[MemoryMatrix] Save error: {exc}")

    def snapshot(self) -> Dict[str, Any]:
        """Returns a thread-safe deep copy of memory contents."""
        with self._lock:
            return copy.deepcopy(self._data)

    def remember(self, key: str, value: str, category: str = "preferences") -> None:
        """Stores or updates a key-value memory item (falls back to add_fact for list categories)."""
        clean_key = str(key).lower().strip().replace(" ", "_")
        clean_val = str(value).strip()
        if not clean_key or not clean_val:
            return
        if category in ("user_facts", "recent_sessions"):
            self.add_fact(f"{clean_key.replace('_', ' ')}: {clean_val}", category=category)
            return
        with self._lock:
            existing = self._data.get(category)
            if not isinstance(existing, dict):
                existing = {}
                self._data[category] = existing
            existing[clean_key] = clean_val
        self.save()

    def update_batch(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        """Applies multiple category updates under lock and saves once."""
        if not isinstance(updates, dict):
            return self.snapshot()
        changed = False
        with self._lock:
            for cat, items in updates.items():
                cat_s = str(cat)
                if isinstance(items, dict):
                    if cat_s in ("user_facts", "recent_sessions"):
                        for k, v in items.items():
                            self._append_fact_unlocked(f"{k}: {v}", category=cat_s)
                            changed = True
                    else:
                        target = self._data.get(cat_s)
                        if not isinstance(target, dict):
                            target = {}
                            self._data[cat_s] = target
                        for k, v in items.items():
                            target[str(k).lower().strip().replace(" ", "_")] = str(v).strip()
                            changed = True
                elif isinstance(items, str) and items.strip():
                    self._append_fact_unlocked(items.strip(), category=cat_s)
                    changed = True
            snap = copy.deepcopy(self._data)
        if changed:
            self.save()
        return snap

    def _append_fact_unlocked(self, clean: str, category: str) -> int:
        facts = self._data.setdefault("user_facts", [])
        low = clean.lower()
        for existing in facts:
            if str(existing.get("fact", "")).strip().lower() == low:
                return int(existing.get("id", -1))
        new_id = self._next_fact_id
        self._next_fact_id += 1
        facts.append({
            "id": new_id,
            "fact": clean,
            "category": category,
            "created_at": time.time(),
            "date": datetime.now().strftime("%Y-%m-%d %H:%M")
        })
        if len(facts) > _MAX_FACTS:
            self._data["user_facts"] = facts[-_MAX_FACTS:]
        return new_id

    def add_fact(self, fact: str, category: str = "general") -> int:
        """Stores a deduplicated conversational fact about the user or system."""
        clean = str(fact or "").strip()
        if not clean:
            return -1
        with self._lock:
            new_id = self._append_fact_unlocked(clean, category=category)
        self.save()
        return new_id

    def delete_fact(self, fact_id: int) -> bool:
        """Removes a fact by its identifier."""
        with self._lock:
            facts = self._data.get("user_facts", [])
            initial_len = len(facts)
            self._data["user_facts"] = [f for f in facts if f.get("id") != fact_id]
            changed = len(self._data["user_facts"]) < initial_len
        if changed:
            self.save()
        return changed

    def get_all_facts(self) -> List[Dict[str, Any]]:
        """Returns a safe copy of all registered facts."""
        with self._lock:
            return copy.deepcopy(self._data.get("user_facts", []))

    def get_preferences(self) -> Dict[str, Any]:
        with self._lock:
            return dict(self._data.get("preferences", {}))

    def recall(self, query: str) -> List[str]:
        """Searches across categories and facts using stopword-filtered token matching."""
        raw_tokens = re.findall(r"[a-z0-9]+", (query or "").lower())
        q_tokens = {t for t in raw_tokens if len(t) >= 2 and t not in _STOPWORDS}
        if not q_tokens:
            return []
        matched: List[str] = []
        with self._lock:
            for cat in ("identity", "preferences", "projects"):
                cat_map = self._data.get(cat, {})
                if not isinstance(cat_map, dict):
                    continue
                for k, v in cat_map.items():
                    text = f"{k.replace('_', ' ')}: {v}"
                    t_tokens = set(re.findall(r"[a-z0-9]+", text.lower()))
                    if q_tokens.intersection(t_tokens):
                        matched.append(text)
            for item in self._data.get("user_facts", []):
                fact_str = str(item.get("fact", ""))
                f_tokens = set(re.findall(r"[a-z0-9]+", fact_str.lower()))
                if q_tokens.intersection(f_tokens):
                    matched.append(fact_str)
        return matched

    def format_prompt_context(self, max_items: int = 15) -> str:
        """Formats long-term memory for insertion into LLM system prompt."""
        from config import get_user_name
        user_name = get_user_name()
        with self._lock:
            lines = [
                "Developer: Soumya Shrichandani is my developer dad and creator.",
                f"User: {user_name}.",
            ]
            prefs = self._data.get("preferences", {})
            if isinstance(prefs, dict) and prefs:
                pref_strs = [f"{k.replace('_', ' ').title()}: {v}" for k, v in prefs.items()]
                lines.append("User Preferences: " + ", ".join(pref_strs))
            facts = self._data.get("user_facts", [])[-max_items:]
            if facts:
                lines.append("Known Facts:")
                for item in facts:
                    if item.get("fact"):
                        lines.append(f" - {item['fact']}")
            return "\n".join(lines)

    def log_session_summary(self, summary: str) -> None:
        """Records a recap of the last conversation."""
        clean = str(summary or "").strip()
        if not clean:
            return
        with self._lock:
            sessions = self._data.setdefault("recent_sessions", [])
            sessions.append({
                "summary": clean,
                "timestamp": time.time(),
                "date": datetime.now().strftime("%Y-%m-%d %H:%M")
            })
            if len(sessions) > _MAX_SESSIONS:
                self._data["recent_sessions"] = sessions[-_MAX_SESSIONS:]
        self.save()


# Global Singleton instance
GLOBAL_MEMORY = MemoryMatrix()
