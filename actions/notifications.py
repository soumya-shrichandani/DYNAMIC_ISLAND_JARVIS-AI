"""
JARVIS - Windows Popup Notification Hub & Smart Reply Engine
Reads native Windows Action Center popup notifications cleanly (zero browser logins or bloat),
summarizes who sent what on startup, protects OTPs, and drafts/sends buddy-style smart replies.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# =========================================================================================
"""

from __future__ import annotations

import datetime
import json
import os
import re
import shutil
import sqlite3
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from config import get_first_name, load_config
from core.action_registry import ToolExecutionResult
from core.safety_gate import GLOBAL_SAFETY_GATE

STATE_FILE = Path(__file__).resolve().parent.parent / "memory" / "notifications_state.json"
_STATE_LOCK = threading.Lock()

# Table-driven AUMID -> friendly app name mapping for Windows Action Center popups
_APP_IDENTITY_RULES: List[Tuple[str, str, str]] = [
    ("whatsapp", "whatsapp", "WhatsApp"),
    ("telegram", "telegram", "Telegram"),
    ("discord", "discord", "Discord"),
    ("instagram", "instagram", "Instagram"),
    ("yourphone", "phone_link", "Phone Link"),
    ("phonelink", "phone_link", "Phone Link"),
    ("outlook", "email", "Outlook"),
    ("hxmail", "email", "Mail"),
    ("olk", "email", "Outlook"),
    ("gmail", "email", "Gmail"),
    ("slack", "slack", "Slack"),
    ("teams", "teams", "Teams"),
    ("spotify", "media", "Spotify"),
    ("chrome", "browser", "Chrome"),
    ("msedge", "browser", "Edge"),
    ("brave", "browser", "Brave"),
    ("firefox", "browser", "Firefox"),
    ("sechealth", "security", "Windows Security"),
    ("defender", "security", "Windows Security"),
]

_WEB_SITE_MAP: List[Tuple[str, str, str]] = [
    ("whatsapp", "whatsapp", "WhatsApp"),
    ("instagram", "instagram", "Instagram"),
    ("mail.google", "email", "Gmail"),
    ("gmail", "email", "Gmail"),
    ("outlook", "email", "Outlook"),
    ("telegram", "telegram", "Telegram"),
    ("discord", "discord", "Discord"),
    ("github", "github", "GitHub"),
    ("linkedin", "linkedin", "LinkedIn"),
]

_OTP_RE = re.compile(
    r"(?:\botp\b|\bverification\s+code\b|\bone[-\s]+time\s+password\b|\bauth(?:entication)?\s+code\b|\bsecurity\s+code\b|\bpasscode\b|\bcvv\b|\blogin\s+code\b)",
    re.IGNORECASE,
)


def _load_state() -> Dict[str, Any]:
    with _STATE_LOCK:
        if not STATE_FILE.exists():
            return {"seen_uids": [], "read_uids": [], "pending_reply": None, "cached_items": []}
        try:
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("seen_uids", [])
                data.setdefault("read_uids", [])
                data.setdefault("pending_reply", None)
                data.setdefault("cached_items", [])
                return data
        except Exception:
            pass
        return {"seen_uids": [], "read_uids": [], "pending_reply": None, "cached_items": []}


def _save_state(state: Dict[str, Any]) -> None:
    with _STATE_LOCK:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        state["seen_uids"] = list(dict.fromkeys(state.get("seen_uids", [])))[-500:]
        state["read_uids"] = list(dict.fromkeys(state.get("read_uids", [])))[-500:]
        state["cached_items"] = list(state.get("cached_items", []))[:40]
        STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def _filetime_to_dt(filetime: int) -> Optional[datetime.datetime]:
    try:
        if not filetime or int(filetime) <= 10**16:
            return None
        epoch = datetime.datetime(1601, 1, 1, tzinfo=datetime.timezone.utc)
        return (epoch + datetime.timedelta(microseconds=int(filetime) // 10)).astimezone()
    except Exception:
        return None


def _parse_toast_xml(raw_payload: Any) -> Tuple[List[str], str]:
    """Extracts ordered text lines and attribution tag from Windows toast XML."""
    if not raw_payload:
        return [], ""
    try:
        xml_str = raw_payload.decode("utf-8", errors="ignore") if isinstance(raw_payload, (bytes, bytearray)) else str(raw_payload)
        xml_str = xml_str.strip()
        if not xml_str.startswith("<"):
            return [], ""
        root = ET.fromstring(xml_str)
    except Exception:
        return [], ""

    lines: List[str] = []
    attribution = ""
    for elem in root.iter():
        tag = elem.tag.split("}")[-1].lower()
        if tag == "text":
            txt = " ".join("".join(elem.itertext()).split())
            if not txt:
                continue
            if (elem.attrib.get("placement") or "").lower() == "attribution":
                attribution = txt
            else:
                lines.append(txt)
    return lines, attribution


def _resolve_app_identity(primary_id: str, title: str, attribution: str) -> Tuple[str, str, str]:
    """Maps raw Windows handler IDs & browser/Phone Link metadata to (app_id, app_name, clean_sender)."""
    pid_low = (primary_id or "").lower()
    attr_low = (attribution or "").lower()
    title_clean = (title or "").strip()

    app_id = "app"
    app_name = "Windows"
    for needle, aid, label in _APP_IDENTITY_RULES:
        if needle in pid_low:
            app_id, app_name = aid, label
            break
    else:
        tail = (primary_id or "App").split("!")[-1].split(".")[-1]
        clean_tail = tail.replace("_", " ").strip().title()
        if clean_tail and not clean_tail.startswith("{"):
            app_name = clean_tail
            app_id = re.sub(r"[^a-z0-9]+", "_", clean_tail.lower()).strip("_") or "app"

    combined_meta = f"{attr_low} {title_clean.lower()}"
    if app_id in ("browser", "phone_link"):
        for needle, mapped_id, mapped_name in _WEB_SITE_MAP:
            if needle in combined_meta:
                app_id = mapped_id
                app_name = f"{mapped_name} (Phone)" if "phone" in pid_low or "yourphone" in pid_low else mapped_name
                break

    sender = title_clean or app_name
    sender = re.sub(r"\s*\((?:WhatsApp|Instagram|Telegram|Messenger)\)\s*$", "", sender, flags=re.IGNORECASE).strip()
    return app_id, app_name, sender


def _is_sensitive_otp(text: str) -> bool:
    return bool(_OTP_RE.search(text or ""))


def _apply_filters_and_mask(items: List[Dict[str, Any]], include_otp: bool = False) -> List[Dict[str, Any]]:
    cfg = load_config().get("notifications", {})
    ignored = {x.strip().lower() for x in cfg.get("ignored_apps", []) if str(x).strip()}
    allowed = {x.strip().lower() for x in cfg.get("allowed_apps", []) if str(x).strip()}
    hide_otp = bool(cfg.get("privacy_hide_otp", True)) and not include_otp

    filtered: List[Dict[str, Any]] = []
    for item in items:
        aname = (item.get("app_name") or "").lower()
        aid = (item.get("app_id") or "").lower()
        if any(ig in aname or ig in aid for ig in ignored):
            continue
        if allowed and not any(al in aname or al in aid for al in allowed):
            continue

        body = str(item.get("body") or "")
        title = str(item.get("title") or "")
        sensitive = _is_sensitive_otp(f"{title} {body}")
        copy_item = dict(item)
        copy_item["is_otp"] = sensitive
        if sensitive and hide_otp:
            copy_item["body"] = "an OTP / verification code (hidden for your privacy)"
        filtered.append(copy_item)
    return filtered


# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# =========================================================================================


def _wpn_db_path() -> Optional[Path]:
    local_app = os.environ.get("LOCALAPPDATA", "")
    if not local_app:
        return None
    p = Path(local_app) / "Microsoft" / "Windows" / "Notifications" / "wpndatabase.db"
    return p if p.exists() else None


def read_windows_notifications(limit: int = 30) -> List[Dict[str, Any]]:
    """Safely reads Windows Action Center toast popup notifications in read-only mode."""
    db_path = _wpn_db_path()
    if db_path is None:
        return []

    query = """
        SELECT n.Id, n.Payload, n.ArrivalTime, n.Tag, h.PrimaryId
        FROM Notification n
        LEFT JOIN NotificationHandler h ON n.HandlerId = h.RecordId
        WHERE LOWER(COALESCE(n.Type, '')) = 'toast'
        ORDER BY n.ArrivalTime DESC
        LIMIT ?
    """
    rows: List[Tuple[Any, ...]] = []
    tmp_copy: Optional[Path] = None
    try:
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=1.0)
            try:
                rows = conn.execute(query, (limit,)).fetchall()
            finally:
                conn.close()
        except sqlite3.OperationalError:
            tmp_copy = Path(tempfile.gettempdir()) / f"jarvis_wpn_{os.getpid()}.db"
            shutil.copy2(db_path, tmp_copy)
            conn = sqlite3.connect(str(tmp_copy), timeout=1.0)
            try:
                rows = conn.execute(query, (limit,)).fetchall()
            finally:
                conn.close()
    except Exception:
        rows = []
    finally:
        if tmp_copy and tmp_copy.exists():
            try:
                tmp_copy.unlink()
            except Exception:
                pass

    results: List[Dict[str, Any]] = []
    for row_id, payload, arrival_ft, tag, primary_id in rows:
        lines, attribution = _parse_toast_xml(payload)
        if not lines:
            continue
        title = lines[0]
        body = " — ".join(lines[1:]).strip() if len(lines) > 1 else ""
        app_id, app_name, sender = _resolve_app_identity(primary_id or "", title, attribution)
        dt = _filetime_to_dt(arrival_ft)
        results.append({
            "uid": f"win:{row_id}:{arrival_ft}",
            "app_id": app_id,
            "app_name": app_name,
            "sender": sender,
            "sender_handle": sender,
            "title": title,
            "body": body or title,
            "timestamp": dt.isoformat() if dt else "",
            "time_label": dt.strftime("%I:%M %p").lstrip("0") if dt else "",
            "ts_epoch": dt.timestamp() if dt else 0.0,
            "source": "windows",
        })
    return results


def collect_all_notifications(
    include_read: bool = False,
    include_otp: bool = False,
    limit: int = 25,
) -> List[Dict[str, Any]]:
    """Collects unread/recent Windows popup notifications cleanly without external logins."""
    cfg = load_config().get("notifications", {})
    if not cfg.get("enabled", True):
        return []

    raw_items = read_windows_notifications(limit=limit)
    seen: set[str] = set()
    unique: List[Dict[str, Any]] = []
    for item in raw_items:
        uid = item.get("uid", "")
        if uid and uid not in seen:
            seen.add(uid)
            unique.append(item)

    filtered = _apply_filters_and_mask(unique, include_otp=include_otp)
    state = _load_state()
    read_set = set(state.get("read_uids", []))
    if not include_read:
        filtered = [it for it in filtered if it.get("uid") not in read_set]

    filtered.sort(key=lambda x: float(x.get("ts_epoch") or 0.0), reverse=True)

    if filtered:
        state["cached_items"] = filtered[:35]
        _save_state(state)

    return filtered[:limit]


# ── Friendly Startup Briefing & Live Background Watcher ────────────────────────
def build_startup_briefing() -> Optional[Tuple[str, str, str, int]]:
    """
    Produces a warm, buddy-style startup summary of current Windows popup notifications.
    Returns (spoken_text, toast_title, toast_body, count) or None if nothing unread.
    """
    cfg = load_config().get("notifications", {})
    if not cfg.get("enabled", True):
        return None

    items = collect_all_notifications(include_read=False, limit=25)
    state = _load_state()
    state["seen_uids"] = list(dict.fromkeys(state.get("seen_uids", []) + [i["uid"] for i in items]))
    _save_state(state)

    if not items:
        return None

    by_app: Dict[str, List[str]] = defaultdict(list)
    for it in items:
        aname = it.get("app_name", "Windows")
        sender = it.get("sender", "someone")
        if sender and sender not in by_app[aname]:
            by_app[aname].append(sender)

    parts: List[str] = []
    for aname, senders in list(by_app.items())[:3]:
        count = sum(1 for it in items if it.get("app_name") == aname)
        who = ", ".join(senders[:2])
        if len(senders) > 2:
            who += f" and {len(senders) - 2} others"
        parts.append(f"{count} on {aname} from {who}")

    first = get_first_name()
    spoken = (
        f"Hey {first}! Quick heads up — you've got {len(items)} notifications waiting: "
        + ", and ".join(parts)
        + ". Want me to read them out, or reply to anyone?"
    )
    toast_title = f"{len(items)} Popup Alerts"
    toast_body = " • ".join(parts)
    return spoken, toast_title, toast_body, len(items)


def poll_new_incoming_notifications() -> List[Dict[str, Any]]:
    """Fast read-only Windows DB diff returning only brand-new incoming popups."""
    cfg = load_config().get("notifications", {})
    if not cfg.get("enabled", True):
        return []

    items = _apply_filters_and_mask(read_windows_notifications(limit=12), include_otp=False)
    state = _load_state()
    seen = set(state.get("seen_uids", []))
    read_set = set(state.get("read_uids", []))

    fresh = [it for it in items if it.get("uid") not in seen and it.get("uid") not in read_set]
    if fresh:
        state["seen_uids"].extend(it["uid"] for it in fresh)
        existing = [c for c in state.get("cached_items", []) if c.get("uid") not in {f["uid"] for f in fresh}]
        state["cached_items"] = (fresh + existing)[:35]
        _save_state(state)
    return fresh


# ── Natural Buddy-Style Formatting & Reply Engine ──────────────────────────────
def _format_notification_list(items: List[Dict[str, Any]], max_speak: int = 5) -> str:
    first = get_first_name()
    if not items:
        return f"All quiet on your popups right now, {first} — nothing new waiting for you."

    lead_ins = ["First up", "Next", "Also", "Plus", "And"]
    chunks: List[str] = []
    for idx, it in enumerate(items[:max_speak]):
        lead = lead_ins[idx] if idx < len(lead_ins) else "Also"
        when = f" around {it['time_label']}" if it.get("time_label") else ""
        sender = it.get("sender") or it.get("title") or "someone"
        app = it.get("app_name") or "Windows"
        body = (it.get("body") or "").strip()
        if body.lower() == sender.lower():
            chunks.append(f"{lead}, {sender} pinged on {app}{when}.")
        else:
            chunks.append(f"{lead}, on {app}, {sender} sent{when} — {body}.")

    if len(items) > max_speak:
        chunks.append(f"And there are {len(items) - max_speak} more sitting in your tray.")
    else:
        chunks.append("Want me to reply to any of these?")
    return " ".join(chunks)


def _find_matching_notification(recipient_query: str = "", app_hint: str = "") -> Optional[Dict[str, Any]]:
    live = collect_all_notifications(include_read=True, limit=25)
    state = _load_state()
    pool = live or state.get("cached_items", [])
    if not pool:
        return None

    rq = (recipient_query or "").strip().lower()
    ah = (app_hint or "").strip().lower()

    for it in pool:
        hay_sender = f"{it.get('sender', '')} {it.get('sender_handle', '')} {it.get('title', '')}".lower()
        hay_app = f"{it.get('app_name', '')} {it.get('app_id', '')}".lower()
        if rq and rq in hay_sender and (not ah or ah in hay_app):
            return it
    if rq:
        for it in pool:
            if rq in f"{it.get('sender', '')} {it.get('body', '')} {it.get('title', '')}".lower():
                return it
    if ah:
        for it in pool:
            if ah in f"{it.get('app_name', '')} {it.get('app_id', '')}".lower():
                return it
    if rq or ah:
        return None
    return pool[0]


def has_pending_reply() -> bool:
    return bool(_load_state().get("pending_reply"))


def _generate_intelligent_reply_text(
    app_name: str,
    sender: str,
    original_message: str,
    user_instruction: str,
) -> str:
    """Crafts a natural, human reply matching conversation context."""
    from core.llm_matrix import GLOBAL_LLM

    first = get_first_name()
    sys_inst = (
        f"You write short, warm, totally natural chat/email replies as {first} replying directly to their friend or contact. "
        "Sound like a real person texting — never stiff or robotic. "
        "Match casual Hinglish if asked, otherwise natural conversational English. "
        "Return ONLY the exact reply text with zero quotes or preamble."
    )
    prompt = (
        f"App: {app_name}\n"
        f"Person: {sender}\n"
        f"Their message: {original_message or '(No message body captured)'}\n"
        f"What {first} wants to say: {user_instruction or 'Send a friendly, smart acknowledgment.'}\n\n"
        "Exact reply message:"
    )
    draft = GLOBAL_LLM.generate_plain_text(sys_inst, prompt, max_tokens=150)
    if draft:
        return draft.strip().strip('"').strip("'")

    inst = (user_instruction or "").strip()
    if inst:
        return inst[0].upper() + inst[1:]
    return f"Hey {sender}, saw your message — catching up with you in a bit!"


def _dispatch_windows_reply(app_name: str, recipient: str, reply_text: str, subject: str = "") -> Tuple[bool, str]:
    """Dispatches confirmed reply via native desktop/web app automation (`send_message` / `messaging`)."""
    norm = (app_name or "").lower().strip()
    rec = (recipient or "").strip()
    body = (reply_text or "").strip()
    if not rec or not body:
        return False, "Tell me who to reply to and what to say."

    if any(k in norm for k in ("email", "mail", "gmail", "outlook")):
        import urllib.parse
        import webbrowser
        mailto = f"mailto:{rec}?subject={urllib.parse.quote('Re: ' + subject if subject else 'Hey')}&body={urllib.parse.quote(body)}"
        webbrowser.open(mailto)
        return True, f"Opened your email draft to {rec} — ready to hit send."

    plat = "WhatsApp"
    for cand, label in (("whatsapp", "WhatsApp"), ("telegram", "Telegram"), ("discord", "Discord"), ("instagram", "Instagram")):
        if cand in norm:
            plat = label
            break

    try:
        from actions.send_message import send_message
        out = send_message(receiver=rec, message_text=body, platform=plat)
        return True, str(out) if out else f"Sent that {plat} reply to {rec}."
    except Exception as exc:
        return False, f"Couldn't auto-send on {plat}: {exc}"


# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# =========================================================================================


def notifications(
    action: str = "summary",
    query: str = "",
    app_name: str = "",
    recipient: str = "",
    reply_instruction: str = "",
    include_otp: bool = False,
    _human_confirmed: bool = False,
) -> ToolExecutionResult:
    """
    Main Windows popup notification handler.
    action: 'summary' | 'read' | 'read_from' | 'draft_reply' | 'send_reply' | 'cancel_reply' | 'mark_read'
    """
    act = (action or "summary").lower().strip()
    cfg = load_config().get("notifications", {})
    first = get_first_name()

    if act == "summary":
        items = collect_all_notifications(include_otp=include_otp)
        if not items:
            return ToolExecutionResult(status="done", message=f"All clear right now, {first} — no new popup notifications.", data={"count": 0, "items": []})
        by_app: Dict[str, List[str]] = defaultdict(list)
        for it in items:
            sender = it.get("sender", "someone")
            if sender not in by_app[it.get("app_name", "Windows")]:
                by_app[it.get("app_name", "Windows")].append(sender)
        parts = [f"{sum(1 for x in items if x.get('app_name') == a)} on {a} from {', '.join(s[:3])}" for a, s in by_app.items()]
        msg = f"You've got {len(items)} notifications right now — " + ", and ".join(parts) + ". Want me to read them out?"
        return ToolExecutionResult(status="done", message=msg, data={"count": len(items), "items": items[:10]})

    if act == "read":
        items = collect_all_notifications(include_read=False, include_otp=include_otp)
        if not items:
            items = collect_all_notifications(include_read=True, include_otp=include_otp, limit=5)
        msg = _format_notification_list(items, max_speak=5)
        return ToolExecutionResult(status="done", message=msg, data={"count": len(items), "items": items[:8]})

    if act == "read_from":
        needle = (query or recipient or app_name or "").strip().lower()
        items = collect_all_notifications(include_read=True, include_otp=include_otp, limit=30)
        matched = [
            it for it in items
            if needle in f"{it.get('app_name', '')} {it.get('app_id', '')} {it.get('sender', '')} {it.get('title', '')} {it.get('body', '')}".lower()
        ]
        if not matched:
            return ToolExecutionResult(status="done", message=f"Nothing from '{query or app_name or recipient}' popped up on Windows recently, {first}.", data={"count": 0})
        msg = _format_notification_list(matched, max_speak=5)
        return ToolExecutionResult(status="done", message=msg, data={"count": len(matched), "items": matched[:6]})

    if act == "mark_read":
        items = collect_all_notifications(include_read=True, limit=40)
        state = _load_state()
        for it in items:
            uid = it.get("uid")
            if uid:
                if uid not in state["read_uids"]:
                    state["read_uids"].append(uid)
                if uid not in state["seen_uids"]:
                    state["seen_uids"].append(uid)
        _save_state(state)
        return ToolExecutionResult(status="done", message=f"Cleared those out for you, {first} — marked all current alerts as read.", data={"marked": len(items)})

    if act == "cancel_reply":
        state = _load_state()
        had = bool(state.get("pending_reply"))
        state["pending_reply"] = None
        _save_state(state)
        msg = "No worries, dropped that draft." if had else "Nothing queued to cancel right now."
        return ToolExecutionResult(status="done", message=msg)

    if act == "draft_reply":
        target = _find_matching_notification(recipient_query=recipient or query, app_hint=app_name)
        resolved_app = app_name or (target.get("app_name") if target else "") or "WhatsApp"
        target_handle = (target.get("sender_handle") or target.get("sender")) if target else ""
        if target_handle and "@" in target_handle and "@" not in (recipient or query or ""):
            resolved_recipient = target_handle
        else:
            resolved_recipient = recipient or query or target_handle
        orig_msg = (target.get("body") if target else "") or ""
        subject = (target.get("title") if target else "") or ""

        if not resolved_recipient:
            return ToolExecutionResult(status="failed", message=f"Tell me who you want to reply to, {first}.")

        draft = _generate_intelligent_reply_text(
            app_name=resolved_app,
            sender=resolved_recipient,
            original_message=orig_msg,
            user_instruction=reply_instruction,
        )
        pending = {
            "app_name": resolved_app,
            "recipient": resolved_recipient,
            "original_message": orig_msg,
            "subject": subject,
            "draft_text": draft,
            "created_at": time.time(),
        }
        state = _load_state()
        state["pending_reply"] = pending
        _save_state(state)

        context_note = f" about '{orig_msg[:60]}'" if orig_msg else ""
        msg = (
            f"For {resolved_recipient} on {resolved_app}{context_note}, how does this sound — "
            f"\"{draft}\" ... Say 'yes, send it' and I'll send it over!"
        )
        return ToolExecutionResult(status="done", message=msg, data=pending)

    if act == "send_reply":
        state = _load_state()
        pending = state.get("pending_reply")

        target_app = app_name or (pending.get("app_name") if pending else "")
        target_rec = recipient or query or (pending.get("recipient") if pending else "")
        body_text = (reply_instruction or (pending.get("draft_text") if pending else "")).strip()
        subject = (pending.get("subject") if pending else "")

        if not target_rec or not body_text:
            return ToolExecutionResult(status="failed", message=f"I don't have a draft ready yet, {first} — tell me who to reply to first.")

        if not target_app:
            matched = _find_matching_notification(recipient_query=target_rec)
            target_app = matched.get("app_name", "WhatsApp") if matched else "WhatsApp"

        if cfg.get("confirm_before_reply", True) and not _human_confirmed:
            approved = GLOBAL_SAFETY_GATE.request_authorization(
                title=f"Send {target_app} Reply?",
                details=f"Recipient: {target_rec}\nPlatform: {target_app}\n\nMessage:\n\"{body_text}\"",
                timeout_seconds=35.0,
            )
            if not approved:
                return ToolExecutionResult(status="cancelled", message="Cancelled — didn't send anything.")

        ok, dispatch_msg = _dispatch_windows_reply(target_app, target_rec, body_text, subject=subject)
        if ok:
            state["pending_reply"] = None
            _save_state(state)
            return ToolExecutionResult(status="done", message=dispatch_msg, data={"app": target_app, "recipient": target_rec})
        return ToolExecutionResult(status="failed", message=dispatch_msg)

    return ToolExecutionResult(status="failed", message=f"Unknown notification action: '{action}'.")


TOOL_DEFINITION = {
    "name": "notifications",
    "description": (
        "Reads native Windows popup notifications across installed desktop & Phone Link apps, "
        "filters by sender/app, drafts friendly context-aware replies, and dispatches replies after user confirmation."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "One of: 'summary', 'read', 'read_from', 'draft_reply', 'send_reply', 'cancel_reply', 'mark_read'",
            },
            "query": {
                "type": "STRING",
                "description": "Search keyword (sender name or app name) for 'read_from'.",
            },
            "app_name": {
                "type": "STRING",
                "description": "Target app name, e.g. 'WhatsApp', 'Telegram', 'Outlook', 'Discord'.",
            },
            "recipient": {
                "type": "STRING",
                "description": "Person or contact to filter or reply to.",
            },
            "reply_instruction": {
                "type": "STRING",
                "description": "Intent or message instruction for drafting a reply.",
            },
            "include_otp": {
                "type": "BOOLEAN",
                "description": "Set True only if user explicitly asked to hear OTP / verification codes.",
            },
        },
        "required": ["action"],
    },
    "handler": notifications,
}
