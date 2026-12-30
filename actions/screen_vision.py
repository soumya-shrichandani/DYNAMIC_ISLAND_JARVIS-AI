"""
JARVIS - Optical Vision & Screen Interaction Engine
Multimodal screen inspection (Gemini Vision) + GUI automation (click, type, hotkey, scroll)
capable of seeing elements on the screen and interacting with them directly.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# =========================================================================================
"""

from __future__ import annotations

import io
import json
import math
import os
import platform
import re
import tempfile
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional, Tuple, Union

from PIL import Image, ImageDraw

from config import get_user_name, load_config
from core import screenact, screenview
from core.action_registry import ToolExecutionResult

_BASE_DIR = Path(__file__).resolve().parent.parent
TEMP_DIR = _BASE_DIR / "config" / "temp"
TEMP_DIR.mkdir(parents=True, exist_ok=True)
_SENSITIVE_TEXT_RE = re.compile(
    r"(?:\b(?:password|passwd|pwd|secret|api[_\s]?key|token|otp|cvv|pin)\b)",
    re.IGNORECASE,
)

_FAST_VISION_MODELS = (
    "gemini-3.5-flash-lite",
    "gemini-flash-lite-latest",
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-flash-latest",
)
_ACCURATE_VISION_MODELS = (
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-flash-latest",
    "gemini-3.5-flash-lite",
    "gemini-flash-lite-latest",
)

# Role hints extracted from natural target phrases like "play button" or "search box".
_ROLE_HINT_WORDS: Tuple[Tuple[Tuple[str, ...], Tuple[str, ...]], ...] = (
    (("searchbox", "textbox", "input", "field", "editbox", "box", "bar"),
     (screenview.ROLE_EDIT, screenview.ROLE_COMBOBOX)),
    (("button", "btn", "icon"), (screenview.ROLE_BUTTON,)),
    (("tab",), (screenview.ROLE_TAB,)),
    (("hyperlink", "link"), (screenview.ROLE_LINK,)),
    (("checkbox", "check", "toggle", "switch"), (screenview.ROLE_CHECKBOX,)),
    (("radio",), (screenview.ROLE_RADIO,)),
    (("menuitem", "menu"), (screenview.ROLE_MENUITEM, screenview.ROLE_MENU)),
    (("dropdown", "combobox", "select"), (screenview.ROLE_COMBOBOX,)),
    (("slider",), (screenview.ROLE_SLIDER,)),
)
# Words that may also appear inside real UI labels (e.g. "New Tab", "File Menu").
_KEEP_IN_QUERY_ROLES = frozenset({"tab", "menu"})
_FILLER_TOKENS = frozenset({"the", "a", "an", "on", "at", "in", "of", "to", "my", "this", "that"})
_IGNORED_WINDOW_CLASSES = frozenset({"Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Progman", "WorkerW", "DV2ControlHost"})

# Recent click/action history for stuck-loop protection.
_RECENT_ACTIONS: Deque[Tuple[float, str, str, int, int, str]] = deque(maxlen=8)
_RECENT_LOCK = threading.Lock()
_LOOP_WINDOW_S = 20.0
_LOOP_PX_RADIUS = 25
_LOOP_MAX_REPEATS = 2  # Refuse the 3rd identical click/action with no screen change.


def capture_screen_image(mask_own: bool = False) -> Optional[str]:
    """Captures primary desktop display to a unique temporary PNG file."""
    try:
        import mss
        with mss.mss() as sct:
            monitor = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
            sct_img = sct.grab(monitor)
            img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
            if mask_own:
                px_per_logical = (img.width / float(monitor["width"])) if monitor.get("width") else 1.0
                img, _rects = _mask_own_windows(img, monitor, px_per_logical)
            fd, tmp_name = tempfile.mkstemp(prefix="jarvis_screen_", suffix=".png", dir=str(TEMP_DIR))
            os.close(fd)
            img.save(tmp_name, format="PNG")
            return tmp_name
    except Exception:
        try:
            from PIL import ImageGrab
            img = ImageGrab.grab()
            if mask_own:
                mon = {"left": 0, "top": 0, "width": img.width, "height": img.height}
                img, _rects = _mask_own_windows(img, mon, 1.0)
            fd, tmp_name = tempfile.mkstemp(prefix="jarvis_screen_", suffix=".png", dir=str(TEMP_DIR))
            os.close(fd)
            img.save(tmp_name, format="PNG")
            return tmp_name
        except Exception as exc:
            print(f"[ScreenVision] Screen capture error: {exc}")
            return None


def capture_webcam_image() -> Optional[str]:
    """Captures a single warmed-up frame from the primary optical camera."""
    cap = None
    try:
        import cv2
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            return None
        # Discard auto-exposure warmup frames.
        for _ in range(4):
            cap.read()
        ret, frame = cap.read()
        if ret and frame is not None:
            fd, tmp_name = tempfile.mkstemp(prefix="jarvis_cam_", suffix=".jpg", dir=str(TEMP_DIR))
            os.close(fd)
            cv2.imwrite(tmp_name, frame)
            return tmp_name
    except Exception as exc:
        print(f"[ScreenVision] Webcam error: {exc}")
    finally:
        if cap is not None:
            try:
                cap.release()
            except Exception:
                pass
    return None


def _encode_pil_to_jpeg(
    im: Image.Image,
    max_size: Tuple[int, int] = (1280, 720),
    quality: int = 82,
) -> bytes:
    """Encodes a PIL image to JPEG bytes without mutating the source image."""
    rgb = im.convert("RGB")
    if rgb.width > max_size[0] or rgb.height > max_size[1]:
        rgb.thumbnail(max_size, Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    rgb.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def _compress_image_to_jpeg(
    image_path: str,
    max_size: Tuple[int, int] = (1280, 720),
    quality: int = 82,
) -> bytes:
    """Compresses image to JPEG for fast multimodal Vision API calls."""
    with Image.open(image_path) as im:
        return _encode_pil_to_jpeg(im, max_size=max_size, quality=quality)


def _get_open_windows_fallback() -> str:
    """Returns active and visible window titles on Windows when offline/no API key."""
    try:
        import win32gui
        fg = win32gui.GetWindowText(win32gui.GetForegroundWindow()).strip()
        titles = []
        def _cb(hwnd, _):
            if win32gui.IsWindowVisible(hwnd):
                t = win32gui.GetWindowText(hwnd).strip()
                if t and t not in titles and len(t) > 1:
                    titles.append(t)
        win32gui.EnumWindows(_cb, None)
        top = ", ".join(titles[:6]) if titles else "Desktop"
        if fg:
            return f"Currently focused on '{fg}'. Visible windows: {top}."
        return f"Visible windows on screen: {top}."
    except Exception:
        return "Screen captured, but no Vision API key is configured to read it."


_VISION_CLIENT = None
_VISION_CLIENT_KEY = ""
_VISION_CLIENT_LOCK = threading.Lock()


def _has_vision_api_key() -> bool:
    cfg = load_config()
    return bool(cfg.get("providers", {}).get("gemini_api_key") or os.environ.get("GEMINI_API_KEY", ""))


def _analyze_bytes_with_vision(
    img_bytes: bytes,
    prompt: str,
    prefer_accurate: bool = False,
) -> Optional[str]:
    """Sends JPEG bytes to Gemini Vision using a thread-safe cached client and model ladder."""
    global _VISION_CLIENT, _VISION_CLIENT_KEY
    cfg = load_config()
    api_key = cfg.get("providers", {}).get("gemini_api_key") or os.environ.get("GEMINI_API_KEY", "")
    if not api_key:
        return None

    try:
        from google import genai
        from google.genai import types

        with _VISION_CLIENT_LOCK:
            if _VISION_CLIENT is None or _VISION_CLIENT_KEY != api_key:
                _VISION_CLIENT = genai.Client(
                    api_key=api_key,
                    http_options=types.HttpOptions(timeout=14000),
                )
                _VISION_CLIENT_KEY = api_key
            client = _VISION_CLIENT

        ladder = _ACCURATE_VISION_MODELS if prefer_accurate else _FAST_VISION_MODELS
        for model_name in ladder:
            try:
                res = client.models.generate_content(
                    model=model_name,
                    contents=[
                        types.Part.from_bytes(data=img_bytes, mime_type="image/jpeg"),
                        prompt,
                    ],
                )
                if res.text:
                    return res.text.strip()
            except Exception as exc:
                print(f"[ScreenVision] Vision model {model_name} failed: {exc}")
                continue
    except Exception as exc:
        print(f"[ScreenVision] Vision client error: {exc}")
    return None


def _analyze_image_with_vision(
    image_path: str,
    prompt: str,
    high_detail: bool = False,
    prefer_accurate: bool = False,
) -> Optional[str]:
    """Sends a compressed JPEG frame from disk to Gemini Vision."""
    try:
        img_bytes = _compress_image_to_jpeg(
            image_path,
            max_size=(1600, 1200) if high_detail else (1280, 720),
            quality=90 if high_detail else 82,
        )
    except Exception as exc:
        print(f"[ScreenVision] Image encode error: {exc}")
        return None
    return _analyze_bytes_with_vision(img_bytes, prompt, prefer_accurate=prefer_accurate)


def _extract_json_object(raw: str) -> Optional[Dict[str, Any]]:
    """Safely extracts the first valid JSON object (preferring one containing 'found')."""
    if not raw:
        return None
    decoder = json.JSONDecoder()
    first_dict: Optional[Dict[str, Any]] = None
    idx = 0
    while True:
        pos = raw.find("{", idx)
        if pos == -1:
            break
        try:
            obj, end = decoder.raw_decode(raw, pos)
            if isinstance(obj, dict):
                if "found" in obj:
                    return obj
                if first_dict is None:
                    first_dict = obj
            idx = end
        except json.JSONDecodeError:
            idx = pos + 1
    return first_dict


def _point_in_rects(x: int, y: int, rects: List[Tuple[int, int, int, int]]) -> bool:
    for left, top, width, height in rects:
        if left <= x < left + width and top <= y < top + height:
            return True
    return False


def _mask_own_windows(
    image: Image.Image,
    monitor: Dict[str, int],
    px_per_logical: float,
) -> Tuple[Image.Image, List[Tuple[int, int, int, int]]]:
    """Masks JARVIS's own visible windows so Vision never reads or clicks our HUD."""
    rects = screenview.own_window_rects()
    if not rects:
        return image, []
    masked = image.copy()
    draw = ImageDraw.Draw(masked)
    ml = float(monitor.get("left", 0))
    mt = float(monitor.get("top", 0))
    for left, top, width, height in rects:
        x1 = int(round((left - ml) * px_per_logical))
        y1 = int(round((top - mt) * px_per_logical))
        x2 = int(round((left + width - ml) * px_per_logical))
        y2 = int(round((top + height - mt) * px_per_logical))
        if x2 <= 0 or y2 <= 0 or x1 >= masked.width or y1 >= masked.height:
            continue
        draw.rectangle(
            [max(0, x1), max(0, y1), min(masked.width, x2), min(masked.height, y2)],
            fill=(24, 24, 28),
        )
    return masked, rects


def _norm_to_logical(
    data: Dict[str, Any],
    monitor: Dict[str, int],
    image_size: Tuple[int, int],
    px_per_logical: float,
) -> Optional[Tuple[int, int]]:
    """Converts normalized 0-1000 box_2d ([ymin, xmin, ymax, xmax]) or (x, y) to logical coords."""
    ml = int(monitor.get("left", 0))
    mt = int(monitor.get("top", 0))
    mw = int(monitor.get("width", 0))
    mh = int(monitor.get("height", 0))
    if mw <= 0 or mh <= 0:
        return None

    nx: Optional[float] = None
    ny: Optional[float] = None

    box_2d = data.get("box_2d")
    if isinstance(box_2d, (list, tuple)) and len(box_2d) == 4:
        try:
            vals = [float(v) for v in box_2d]
            if all(math.isfinite(v) for v in vals):
                y1, x1 = min(vals[0], vals[2]), min(vals[1], vals[3])
                y2, x2 = max(vals[0], vals[2]), max(vals[1], vals[3])
                if 0.0 <= x1 <= x2 <= 1000.0 and 0.0 <= y1 <= y2 <= 1000.0:
                    nx, ny = (x1 + x2) / 2.0, (y1 + y2) / 2.0
        except (TypeError, ValueError):
            pass

    if nx is None or ny is None:
        raw_x, raw_y = data.get("x"), data.get("y")
        try:
            fx, fy = float(raw_x), float(raw_y)
            if math.isfinite(fx) and math.isfinite(fy):
                if 0.0 <= fx <= 1000.0 and 0.0 <= fy <= 1000.0:
                    nx, ny = fx, fy
                else:
                    # Reject out-of-range garbage unless clearly pixel coords inside this capture.
                    iw, ih = image_size
                    if 0.0 <= fx < iw and 0.0 <= fy < ih and px_per_logical > 0:
                        lx = ml + int(round(fx / px_per_logical))
                        ly = mt + int(round(fy / px_per_logical))
                        if ml <= lx < ml + mw and mt <= ly < mt + mh:
                            return (lx, ly)
        except (TypeError, ValueError):
            pass

    if nx is None or ny is None:
        return None

    lx = ml + int(round((nx / 1000.0) * mw))
    ly = mt + int(round((ny / 1000.0) * mh))
    lx = max(ml, min(ml + mw - 1, lx))
    ly = max(mt, min(mt + mh - 1, ly))
    return (lx, ly)


def _top_non_self_window_windows() -> Optional[Tuple[str, str, int, int, Tuple[int, int, int, int]]]:
    """Finds the frontmost visible non-JARVIS app window in Z-order on Windows."""
    if platform.system() != "Windows":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        callback = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
        user32.IsWindowVisible.argtypes = [wintypes.HWND]
        user32.IsWindowVisible.restype = wintypes.BOOL
        user32.IsIconic.argtypes = [wintypes.HWND]
        user32.IsIconic.restype = wintypes.BOOL
        user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user32.GetClassNameW.restype = ctypes.c_int
        user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
        user32.GetWindowTextLengthW.restype = ctypes.c_int
        user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user32.GetWindowTextW.restype = ctypes.c_int
        user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        user32.GetWindowThreadProcessId.restype = wintypes.DWORD
        user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        user32.GetWindowRect.restype = wintypes.BOOL
        user32.EnumWindows.argtypes = [callback, wintypes.LPARAM]
        user32.EnumWindows.restype = wintypes.BOOL

        scale = screenview.scale_factor()
        found: List[Tuple[str, str, int, int, Tuple[int, int, int, int]]] = []

        def _visit(hwnd, _param):
            if found:
                return False
            try:
                if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                    return True
                cls_buf = ctypes.create_unicode_buffer(64)
                user32.GetClassNameW(hwnd, cls_buf, 64)
                if cls_buf.value in _IGNORED_WINDOW_CLASSES:
                    return True
                length = user32.GetWindowTextLengthW(hwnd)
                if length <= 0:
                    return True
                title_buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, title_buf, length + 1)
                title = title_buf.value.strip()
                if not title:
                    return True
                pid = wintypes.DWORD(0)
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                pid_val = int(pid.value)
                if not pid_val or screenview.is_own_pid(pid_val):
                    return True
                rect = wintypes.RECT()
                if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                    return True
                w, h = rect.right - rect.left, rect.bottom - rect.top
                if w < 100 or h < 60:
                    return True
                proc_name = ""
                try:
                    import psutil
                    proc_name = str(psutil.Process(pid_val).name() or "")
                except Exception:
                    pass
                logical_rect = (
                    int(round(rect.left * scale)),
                    int(round(rect.top * scale)),
                    int(round(w * scale)),
                    int(round(h * scale)),
                )
                found.append((proc_name, title, pid_val, int(hwnd), logical_rect))
                return False
            except Exception:
                return True

        user32.EnumWindows(callback(_visit), 0)
        return found[0] if found else None
    except Exception:
        return None


def _get_target_view() -> screenview.View:
    """Scans the foreground window via UIA, or the top app behind JARVIS's Dynamic Island."""
    view = screenview.look(allow_ocr=False)
    if view.source != "self":
        return view

    # User interacted with the Dynamic Island right before asking to click; inspect the window beneath it.
    top = _top_non_self_window_windows()
    if top is None:
        return view

    proc_name, title, pid_val, hwnd, win_rect = top
    started = time.monotonic()
    deadline = started + screenview.SCAN_BUDGET_S
    scale = screenview.scale_factor()
    window_key = f"{screenview.fold(proc_name)}|{screenview.fold(title)}"
    fallback = screenview.View(
        os_name=view.os_name,
        app=proc_name,
        title=title,
        pid=pid_val,
        bounds=view.bounds,
        window_rect=win_rect,
        windows=view.windows,
        source="uia",
        degraded=True,
    )
    if screenview._is_slow(window_key):
        fallback.reason = "this window's accessibility tree was too slow earlier"
        fallback.digest = fallback.stable_digest = screenview._digest_pixels()
        return fallback

    try:
        elements = screenview._scan_windows(hwnd, scale, deadline)
        fallback.elements = elements
        if elements:
            thin = screenview._thinness_reason(proc_name, elements, win_rect)
            fallback.degraded = bool(thin)
            fallback.reason = thin
            fallback.digest = screenview._digest_elements(proc_name, title, elements)
            fallback.stable_digest = screenview._digest_stable(proc_name, title, elements)
        else:
            fallback.reason = "this window exposes no accessibility information"
            fallback.digest = fallback.stable_digest = screenview._digest_pixels()
    except TimeoutError:
        screenview._mark_slow(window_key)
        fallback.reason = "this window's accessibility tree timed out"
        fallback.digest = fallback.stable_digest = screenview._digest_pixels()
    except Exception as exc:
        fallback.reason = f"accessibility scan failed: {exc}"
        fallback.digest = fallback.stable_digest = screenview._digest_pixels()
    fallback.scan_ms = (time.monotonic() - started) * 1000.0
    return fallback


def _parse_target_query(target: str) -> Tuple[str, str, Tuple[str, ...], List[str]]:
    """Extracts (core_folded, raw_folded, role_hints, meaningful_tokens) from a target phrase."""
    raw_text = (target or "").strip().casefold()
    raw_folded = screenview.fold(target)
    tokens = [t for t in re.split(r"[^a-z0-9]+", raw_text) if t]
    role_hints: List[str] = []
    kept: List[str] = []

    for tok in tokens:
        if tok in _FILLER_TOKENS:
            continue
        matched_role = False
        for trigger_words, roles in _ROLE_HINT_WORDS:
            if tok in trigger_words:
                for r in roles:
                    if r not in role_hints:
                        role_hints.append(r)
                matched_role = True
                break
        if not matched_role or tok in _KEEP_IN_QUERY_ROLES:
            kept.append(tok)

    # Keep the meaningful query even when the whole target was a role word like "search box".
    core_words = kept or [t for t in tokens if t not in _FILLER_TOKENS]
    core_folded = screenview.fold(" ".join(core_words)) or raw_folded
    return core_folded, raw_folded, tuple(role_hints), kept


def _is_clickable_candidate(
    el: screenview.Element,
    vrect: Dict[str, int],
    screen_area: int,
    own_rects: List[Tuple[int, int, int, int]],
) -> bool:
    if not el.enabled or el.width < 2 or el.height < 2:
        return False
    cx, cy = el.center
    vl, vt = int(vrect.get("left", 0)), int(vrect.get("top", 0))
    vw, vh = int(vrect.get("width", 0)), int(vrect.get("height", 0))
    if vw > 0 and vh > 0 and not (vl <= cx < vl + vw and vt <= cy < vt + vh):
        return False
    if screen_area > 0 and el.area >= screenact.OVERSIZED_FRACTION * screen_area:
        return False
    if own_rects and _point_in_rects(cx, cy, own_rects):
        return False
    return True


def _find_best_uia_element(
    view: screenview.View,
    target: str,
    *,
    for_typing: bool = False,
) -> Optional[screenview.Element]:
    """Returns a high-confidence UIA Element matching `target`, or None to fall back to Vision."""
    if not view.elements or view.source == "self":
        return None

    core, raw, role_hints, kept_tokens = _parse_target_query(target)
    if not core and not raw:
        return None

    vrect = screenview.virtual_rect()
    screen_area = int(vrect.get("width", 0)) * int(vrect.get("height", 0))
    own_rects = screenview.own_window_rects()
    preferred_roles = set(role_hints)
    if for_typing and not preferred_roles:
        preferred_roles = {screenview.ROLE_EDIT, screenview.ROLE_COMBOBOX}

    # Include protected fields when typing so screenact.type_text can explicitly refuse password boxes.
    queries = [q for q in dict.fromkeys((raw, core)) if q]
    scored: List[Tuple[int, int, int, screenview.Element]] = []
    seen_eids: set[int] = set()

    for el in view.elements:
        if el.eid in seen_eids:
            continue
        if not el.interactable and el.role not in preferred_roles:
            continue
        if not _is_clickable_candidate(el, vrect, screen_area, own_rects):
            continue

        hay_name_raw = (el.name or "").strip().casefold()
        hay_name = screenview.fold(el.name)
        hay_value = screenview.fold(el.value)
        if not hay_name and not hay_value:
            continue

        rank: Optional[int] = None
        core_phrase = " ".join(kept_tokens)
        for q in queries:
            if hay_name and hay_name == q:
                rank = 0
                break
            if hay_value and hay_value == q:
                rank = 1
                break
            if hay_name and len(q) >= 2 and hay_name.startswith(q):
                rank = 2
                break
            if core_phrase and hay_name_raw and len(core_phrase) >= 3 and re.search(rf"\b{re.escape(core_phrase)}\b", hay_name_raw):
                rank = 3
                break
            if hay_name and len(q) >= 3 and q in hay_name:
                rank = 4
                break

        if rank is None and kept_tokens and hay_name_raw:
            name_tokens = set(re.findall(r"[a-z0-9]+", hay_name_raw))
            if all(tok in name_tokens for tok in kept_tokens):
                rank = 5

        if rank is None:
            continue

        # Favor elements matching any role hint (e.g. "play button" -> Role=button over static text).
        role_penalty = 0 if (preferred_roles and el.role in preferred_roles) else (1 if preferred_roles else 0)
        # Smaller interactable controls beat wide parent wrappers.
        seen_eids.add(el.eid)
        scored.append((rank, role_penalty, el.area, el))

    if not scored:
        return None
    scored.sort(key=lambda item: (item[0], item[1], item[2]))
    return scored[0][3]


def _locate_via_vision(
    target: str,
    view: Optional[screenview.View] = None,
) -> Tuple[Optional[screenact.Point], str]:
    """Captures the target monitor (with JARVIS UI masked) and grounds `target` via Gemini box_2d."""
    try:
        monitor = screenview.monitor_rect(view)
        image, monitor, px_per_logical = screenview.capture(monitor)
    except Exception as exc:
        return None, f"Failed to capture the screen: {exc}"

    masked, own_rects = _mask_own_windows(image, monitor, px_per_logical)
    try:
        img_bytes = _encode_pil_to_jpeg(masked, max_size=(1920, 1080), quality=92)
    except Exception as exc:
        return None, f"Failed to encode screenshot: {exc}"

    prompt = (
        f"Find the exact clickable UI element on this desktop screenshot described as: '{target}'.\n"
        "Ignore any solid dark-gray masked rectangles.\n"
        "Return ONLY one valid JSON object using 0-1000 normalized coordinates "
        "where ymin/xmin/ymax/xmax are in [0, 1000] (0,0 = top-left, 1000,1000 = bottom-right):\n"
        '{"found": true, "box_2d": [ymin, xmin, ymax, xmax], "label": "<short visible label>"}\n'
        'If it is not clearly visible on screen, return: {"found": false, "label": "not visible"}'
    )
    raw = _analyze_bytes_with_vision(img_bytes, prompt, prefer_accurate=True)
    if not raw:
        return None, "Vision grounding returned no response (check your Gemini API key or internet connection)."

    data = _extract_json_object(raw)
    if not data or not data.get("found"):
        return None, f"I looked at the screen but couldn't spot '{target}'."

    coords = _norm_to_logical(data, monitor, masked.size, px_per_logical)
    if coords is None:
        return None, f"Vision returned invalid coordinates for '{target}'."

    lx, ly = coords
    if own_rects and _point_in_rects(lx, ly, own_rects):
        return None, "JARVIS's Dynamic Island is covering that spot — move or collapse it first."

    label = str(data.get("label") or target).strip() or target
    return screenact.Point(lx, ly, origin="vision", label=label), ""


def _resolve_target(
    target: str,
    *,
    for_typing: bool = False,
) -> Tuple[Optional[Union[screenview.Element, screenact.Point]], screenview.View, str]:
    """Tries exact UIA accessibility element lookup first, then falls back to DPI-aware Vision."""
    view = _get_target_view()
    el = _find_best_uia_element(view, target, for_typing=for_typing)
    if el is not None:
        return el, view, ""
    pt, err = _locate_via_vision(target, view=view)
    return pt, view, err


def _locate_element_on_screen(target: str) -> Optional[Tuple[int, int, str]]:
    """Backwards-compatible wrapper returning (logical_x, logical_y, label) or None."""
    resolved, _view, _err = _resolve_target(target)
    if resolved is None:
        return None
    if isinstance(resolved, screenview.Element):
        cx, cy = resolved.center
        return (cx, cy, resolved.label)
    return (resolved.x, resolved.y, resolved.label)


def _check_stuck_loop(action: str, target_key: str, px: int, py: int, digest: str) -> bool:
    """Returns True if this same action already repeated twice recently with no screen change."""
    now = time.monotonic()
    with _RECENT_LOCK:
        recent = [
            entry for entry in _RECENT_ACTIONS
            if (now - entry[0]) <= _LOOP_WINDOW_S
            and entry[1] == action
            and (
                (abs(entry[3] - px) <= _LOOP_PX_RADIUS and abs(entry[4] - py) <= _LOOP_PX_RADIUS)
                or (target_key and entry[2] == target_key)
            )
            and (not digest or not entry[5] or entry[5] == digest)
        ]
    return len(recent) >= _LOOP_MAX_REPEATS


def _record_action(action: str, target_key: str, px: int, py: int, digest: str) -> None:
    with _RECENT_LOCK:
        _RECENT_ACTIONS.append((time.monotonic(), action, target_key, px, py, digest))


def _normalize_scroll(amount: int) -> Tuple[str, int]:
    """Converts legacy wheel delta (e.g. -500) or notch count (e.g. -4) to (direction, notches). Returns notches=0 when amount==0."""
    try:
        val = int(amount) if amount is not None else 0
    except (TypeError, ValueError):
        return "down", 0
    if val == 0:
        return "down", 0
    direction = "up" if val > 0 else "down"
    mag = abs(val)
    if mag >= 60:
        notches = max(1, min(20, int(round(mag / 120.0))))
    else:
        notches = max(1, min(20, mag))
    return direction, notches


def _is_focused_element_protected() -> bool:
    """Checks whether the currently focused accessibility control is marked protected (password/PIN)."""
    try:
        view = screenview.look(allow_ocr=False)
        for el in view.elements:
            if el.focused and el.protected:
                return True
    except Exception:
        pass
    return False


def _is_allowed_snip_path(path_str: str) -> bool:
    try:
        candidate = Path(path_str).expanduser().resolve()
        allowed_roots = [
            TEMP_DIR.resolve(),
            (_BASE_DIR / "config").resolve(),
            Path(tempfile.gettempdir()).resolve(),
        ]
        return candidate.is_file() and any(candidate.is_relative_to(r) for r in allowed_roots)
    except Exception:
        return False


def _cleanup_temp_file(path_str: Optional[str]) -> None:
    if not path_str:
        return
    try:
        p = Path(path_str).resolve()
        if p.is_relative_to(TEMP_DIR.resolve()):
            p.unlink(missing_ok=True)
    except Exception:
        pass


# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================


def screen_vision(source: str = "screen", question: str = "") -> ToolExecutionResult:
    """Captures and visually analyzes the desktop screen or webcam using multimodal AI."""
    user = get_user_name()
    src = str(source or "screen").lower().strip()

    if src in ("screen", "desktop", "display"):
        path = capture_screen_image(mask_own=True)
        if not path or not os.path.exists(path):
            return ToolExecutionResult(status="failed", message="Failed to capture desktop screen.")
        try:
            prompt = str(question or "").strip() or (
                "Briefly describe what is currently open and visible on this computer screen "
                "in 2-3 natural, helpful sentences. Ignore any solid dark-gray masked rectangles."
            )
            analysis = _analyze_image_with_vision(path, prompt)
            if analysis:
                return ToolExecutionResult(
                    status="done",
                    message=analysis,
                    data={"type": "screen", "analysis": analysis},
                )
            if _has_vision_api_key():
                return ToolExecutionResult(
                    status="failed",
                    message=f"Vision API call failed for the screen capture, {user}. Check your key or network connection.",
                    data={"type": "screen"},
                )
            fallback_info = _get_open_windows_fallback()
            return ToolExecutionResult(
                status="unverified",
                message=f"{fallback_info} (Add your Gemini API key in Settings for full visual reading, {user}.)",
                data={"type": "screen"},
            )
        finally:
            _cleanup_temp_file(path)

    elif src in ("camera", "webcam"):
        path = capture_webcam_image()
        if not path or not os.path.exists(path):
            return ToolExecutionResult(status="failed", message="Could not access the webcam.")
        try:
            if str(question or "").strip():
                analysis = _analyze_image_with_vision(path, str(question).strip())
                if analysis:
                    return ToolExecutionResult(
                        status="done",
                        message=analysis,
                        data={"type": "camera", "analysis": analysis},
                    )
                if _has_vision_api_key():
                    return ToolExecutionResult(
                        status="failed",
                        message=f"Vision API call failed for the webcam frame, {user}.",
                        data={"type": "camera"},
                    )
                return ToolExecutionResult(
                    status="unverified",
                    message=f"Captured webcam frame, {user}, but no Vision API key is configured to analyze it.",
                    data={"type": "camera"},
                )
            size_kb = round(os.path.getsize(path) / 1024, 1)
            return ToolExecutionResult(
                status="done",
                message=f"Webcam snapshot captured ({size_kb} KB), {user}.",
                data={"type": "camera", "size_kb": size_kb},
            )
        finally:
            _cleanup_temp_file(path)

    return ToolExecutionResult(status="failed", message=f"Unknown vision sensor: '{source}'")


def screen_interact(
    action: str = "click",
    target: str = "",
    text: str = "",
    x: Optional[int] = None,
    y: Optional[int] = None,
    keys: str = "",
    amount: int = 0,
    press_enter: bool = False,
    max_steps: int = 8,
) -> ToolExecutionResult:
    """
    Sees the screen and performs safe, element-first mouse/keyboard interactions:
      - 'click', 'double_click', 'right_click': matches Windows UIA elements first,
        then falls back to DPI-aware, masked Gemini Vision box_2d grounding.
      - 'type': focuses `target` (fails if not found, refuses password fields), then
        types Unicode text via SendInput/clipboard (and Enter if `press_enter=True`).
      - 'hotkey' / 'press': normalizes key aliases and presses combo like 'ctrl+c', 'alt+tab'.
      - 'scroll': accepts wheel deltas (e.g. -500) or notch counts (e.g. -4), optionally over `target`.
      - 'guide': highlights `target` with a glowing click-through box + arrow WITHOUT clicking.
      - 'guide_steps': runs multi-step Visual Guide Mode highlighting one step at a time.
      - 'auto_task': executes a multi-step UI goal autonomously (Observe -> Act -> Verify).
    """
    user = get_user_name()
    act = action.lower().strip()

    if act in ("click", "left_click", "double_click", "right_click"):
        resolved: Optional[Union[screenview.Element, screenact.Point]] = None
        view: Optional[screenview.View] = None
        target_str = (target or "").strip()

        if x is not None and y is not None:
            resolved = screenact.Point(int(x), int(y), origin="user", label=target_str or f"({int(x)},{int(y)})")
        elif target_str:
            resolved, view, err = _resolve_target(target_str)
            if resolved is None:
                return ToolExecutionResult(
                    status="failed",
                    message=err or f"I looked at the screen but couldn't spot '{target_str}', {user}.",
                )
        else:
            return ToolExecutionResult(status="failed", message="Tell me what to click on screen.")

        if isinstance(resolved, screenview.Element):
            px, py = resolved.center
            label = resolved.label or target_str
            origin = "element"
            expect_proc = (
                view.app if (view and view.app and view.app.lower() != "applicationframehost.exe") else ""
            )
        else:
            px, py = resolved.x, resolved.y
            label = resolved.label or target_str
            origin = resolved.origin
            expect_proc = ""

        digest_before = view.stable_digest if view else ""
        target_key = screenview.fold(target_str or label)
        if _check_stuck_loop(act, target_key, px, py, digest_before):
            return ToolExecutionResult(
                status="failed",
                message=(
                    f"Stopped repeating {act} on '{label}' — the last two attempts didn't change the screen, "
                    f"{user}. Check if another window or dialog is blocking it."
                ),
                data={"x": px, "y": py, "target": label, "origin": origin, "loop_stopped": True},
            )

        if act == "double_click":
            res = screenact.double_click(resolved, expect_process=expect_proc)
        elif act == "right_click":
            res = screenact.right_click(resolved, expect_process=expect_proc)
        else:
            res = screenact.click(resolved, expect_process=expect_proc)

        if not res.ok:
            return ToolExecutionResult(
                status="failed",
                message=f"Couldn't click '{label}': {res.error}",
                data={"x": px, "y": py, "target": label, "origin": origin},
            )

        _record_action(act, target_key, px, py, digest_before)
        how = "exact UI element" if origin == "element" else ("vision box" if origin == "vision" else "coordinates")
        warn_suffix = f" Note: {'; '.join(res.warnings)}." if res.warnings else ""
        verb = {"double_click": "Double-clicked", "right_click": "Right-clicked"}.get(act, "Clicked")
        return ToolExecutionResult(
            status="done",
            message=f"{verb} '{label}' at ({res.point[0]}, {res.point[1]}) via {how}, {user}.{warn_suffix}",
            data={
                "x": res.point[0],
                "y": res.point[1],
                "target": label,
                "origin": origin,
                "warnings": list(res.warnings),
            },
        )

    elif act in ("type", "write", "input"):
        if not text:
            return ToolExecutionResult(status="failed", message="No text provided to type.")

        target_obj: Optional[Union[screenview.Element, screenact.Point]] = None
        target_str = (target or "").strip()
        if x is not None and y is not None:
            target_obj = screenact.Point(int(x), int(y), origin="user", label=target_str or "target field")
        elif target_str:
            target_obj, _view, err = _resolve_target(target_str, for_typing=True)
            if target_obj is None:
                return ToolExecutionResult(
                    status="failed",
                    message=err or f"Couldn't find '{target_str}' to type into, {user}.",
                )

        # Guard protected fields when typing via Point or directly into focused control.
        if target_obj is None and _is_focused_element_protected():
            return ToolExecutionResult(
                status="failed",
                message="Refused to type into a protected/password field.",
            )
        if isinstance(target_obj, screenact.Point):
            click_check = screenact.click(target_obj)
            if not click_check.ok:
                return ToolExecutionResult(
                    status="failed",
                    message=f"Couldn't focus target field: {click_check.error}",
                )
            time.sleep(0.05)
            if _is_focused_element_protected():
                return ToolExecutionResult(
                    status="failed",
                    message="Refused to type into a protected/password field.",
                )
            target_obj = None

        res = screenact.type_text(text, target=target_obj)
        if not res.ok:
            return ToolExecutionResult(
                status="failed",
                message=f"Couldn't type: {res.error}",
                data={"target": res.target, "origin": res.origin},
            )

        is_sensitive = bool(_SENSITIVE_TEXT_RE.search(target_str) or _SENSITIVE_TEXT_RE.search(text))
        display_text = "[redacted]" if is_sensitive else text

        if press_enter:
            enter_res = screenact.press("enter")
            if not enter_res.ok:
                return ToolExecutionResult(
                    status="unverified",
                    message=f"Typed '{display_text}', but couldn't press Enter: {enter_res.error}",
                    data={"text": display_text, "target": res.target, "origin": res.origin},
                )

        return ToolExecutionResult(
            status="done",
            message=f"Typed '{display_text}' on screen, {user}.",
            data={"text": display_text, "target": res.target, "origin": res.origin},
        )

    elif act in ("hotkey", "press", "key"):
        combo = (keys or target or text).strip()
        if not combo:
            return ToolExecutionResult(status="failed", message="No key or hotkey specified.")
        res = screenact.press(combo)
        if not res.ok:
            return ToolExecutionResult(
                status="failed",
                message=f"Couldn't press {combo}: {res.error}",
            )
        return ToolExecutionResult(
            status="done",
            message=f"Pressed {res.target or combo}, {user}.",
            data={"keys": res.target or combo},
        )

    elif act == "scroll":
        direction, notches = _normalize_scroll(amount)
        if notches == 0:
            return ToolExecutionResult(
                status="done",
                message=f"No scroll performed (amount=0), {user}.",
                data={"direction": direction, "notches": 0},
            )
        scroll_target: Optional[Union[screenview.Element, screenact.Point]] = None
        target_str = (target or "").strip()
        if x is not None and y is not None:
            scroll_target = screenact.Point(int(x), int(y), origin="user", label=target_str or "scroll area")
        elif target_str:
            scroll_target, _view, err = _resolve_target(target_str)
            if scroll_target is None:
                return ToolExecutionResult(
                    status="failed",
                    message=err or f"Couldn't find scroll target '{target_str}', {user}.",
                )

        res = screenact.scroll(direction, notches, target=scroll_target)
        if not res.ok:
            return ToolExecutionResult(
                status="failed",
                message=f"Couldn't scroll {direction}: {res.error}",
            )
        return ToolExecutionResult(
            status="done",
            message=f"Scrolled {direction}, {user}.",
            data={"direction": direction, "notches": notches},
        )

    elif act in ("guide", "highlight", "point", "show"):
        target_str = (target or text or "").strip()
        if not target_str:
            return ToolExecutionResult(status="failed", message="Tell me what element on screen to highlight.")
        resolved, _view, err = _resolve_target(target_str)
        if resolved is None:
            return ToolExecutionResult(
                status="failed",
                message=err or f"I looked at the screen but couldn't spot '{target_str}' to highlight, {user}.",
            )
        if isinstance(resolved, screenview.Element):
            l, t, w, h = resolved.rect
            label = resolved.label or target_str
        else:
            w, h = 110, 48
            l, t = int(resolved.x) - w // 2, int(resolved.y) - h // 2
            label = resolved.label or target_str
        caption = text.strip() if (text and text.strip() and text.strip() != target_str) else f"Click '{label}'"
        from core.engine import GLOBAL_ENGINE
        shown = GLOBAL_ENGINE.request_guide(l, t, w, h, label=caption, step_text="GUIDE", duration_s=7.0)
        return ToolExecutionResult(
            status="done" if shown else "unverified",
            message=(
                f"Highlighted '{label}' on screen without clicking, {user}."
                if shown
                else f"Located '{label}' at ({l + w // 2}, {t + h // 2}), though the Visual Guide overlay isn't attached."
            ),
            data={"target": label, "rect": [l, t, w, h], "clicked": False},
        )

    elif act in ("guide_steps", "walkthrough"):
        goal_str = (target or text or "").strip()
        if not goal_str:
            return ToolExecutionResult(status="failed", message="Tell me what task you want me to guide you through.")
        from core.auto_driver import run_autonomous_task
        from core.engine import GLOBAL_ENGINE
        return run_autonomous_task(
            goal_str,
            max_steps=max_steps,
            mode="guide",
            status_cb=lambda m: GLOBAL_ENGINE.log(m, "GUIDE"),
            guide_cb=GLOBAL_ENGINE.request_guide,
        )

    elif act in ("auto_task", "multi_step", "automate", "drive"):
        goal_str = (target or text or "").strip()
        if not goal_str:
            return ToolExecutionResult(status="failed", message="Give me the full task you want completed in one go.")
        from core.auto_driver import run_autonomous_task
        from core.engine import GLOBAL_ENGINE
        return run_autonomous_task(
            goal_str,
            max_steps=max_steps,
            mode="drive",
            status_cb=lambda m: GLOBAL_ENGINE.log(m, "AUTO"),
        )

    return ToolExecutionResult(status="failed", message=f"Unknown screen action: '{action}'")


def explain_screen_doubt(image_path: str = "", question: str = "") -> ToolExecutionResult:
    """
    Explains whatever concept, math problem, diagram, code, or error is on the full screen
    or in a snipped crop image (restricted to app temp/snip directory).
    """
    user = get_user_name()
    raw_path = str(image_path or "").strip()
    is_snip = False
    created_temp = False

    if raw_path:
        if not _is_allowed_snip_path(raw_path):
            return ToolExecutionResult(
                status="failed",
                message="image_path must point to an image inside the JARVIS temp/snip folder.",
            )
        target_path = str(Path(raw_path).expanduser().resolve())
        is_snip = True
    else:
        captured = capture_screen_image(mask_own=True)
        if not captured or not os.path.exists(captured):
            return ToolExecutionResult(status="failed", message="Could not capture the screen.")
        target_path = captured
        created_temp = True

    try:
        user_q = str(question or "").strip()
        q_clause = f"The user specifically asked: '{user_q}'.\n" if user_q else ""
        region_label = "selected screen snip" if is_snip else "computer screen"

        prompt = (
            f"You are Jarvis, a chill, super smart study buddy sitting next to your friend looking at their {region_label}.\n"
            f"{q_clause}"
            "Explain what is shown clearly and simply so they actually get it fast before an exam:\n"
            "- ALWAYS reply in pure, plain, easy-to-understand English.\n"
            "- Start with a 1-2 sentence intuitive takeaway (no formal intro, no 'Certainly').\n"
            "- Then give 2-4 short crisp bullet points or numbered steps if it's a math/physics/code solve.\n"
            "- CRITICAL FOR SPEECH: NEVER use raw LaTeX or dollar signs ($ or $$, \\frac, \\sqrt, \\times, ^, _). "
            "Write clean spoken-friendly notation like 'x squared', 'square root of b squared minus 4ac', 'divided by 2a', or plain Unicode 'x²', '√', '±', '×'.\n"
            "- Keep total length tight and readable (roughly 60-140 words)."
        )

        analysis = _analyze_image_with_vision(target_path, prompt, high_detail=is_snip)
        if analysis:
            return ToolExecutionResult(
                status="done",
                message=analysis,
                data={"type": "snip_explain" if is_snip else "screen_explain", "analysis": analysis},
            )

        return ToolExecutionResult(
            status="failed",
            message=f"Couldn't reach Vision right now, {user} — double-check your Gemini API key in Settings.",
        )
    finally:
        if created_temp:
            _cleanup_temp_file(target_path)


def dictation_control(action: str = "start") -> ToolExecutionResult:
    """Starts, stops, or reports status of real-time Live Voice Dictation."""
    from core.dictation import GLOBAL_DICTATION

    act = str(action or "start").strip().lower()
    user = get_user_name()
    if act in ("start", "on", "enable", "begin"):
        started = GLOBAL_DICTATION.start()
        return ToolExecutionResult(
            status="done",
            message=(
                f"Live typing is active, {user}. Focus any text box and speak — say 'stop dictation' or tap Escape twice to finish."
                if started
                else f"Live dictation is already running, {user}."
            ),
            data={"active": True},
        )
    if act in ("stop", "off", "disable", "end"):
        total = GLOBAL_DICTATION.stop("tool")
        return ToolExecutionResult(
            status="done",
            message=f"Live dictation stopped — typed {total} characters, {user}.",
            data={"active": False, "typed_chars": total},
        )
    if act in ("status", "check"):
        return ToolExecutionResult(
            status="done",
            message=f"Live dictation is currently {'ACTIVE' if GLOBAL_DICTATION.active else 'OFF'}, {user}.",
            data={"active": GLOBAL_DICTATION.active},
        )
    return ToolExecutionResult(status="failed", message=f"Unknown dictation action: '{action}'. Use 'start', 'stop', or 'status'.")


TOOL_DEFINITION = [
    {
        "name": "dictation",
        "description": (
            "Controls Live Voice Dictation so whatever the user speaks is typed directly into the focused text box "
            "in real time. Use when the user says things like 'type what I say', 'write down what I speak', "
            "'start dictation', 'live typing', or 'stop dictation'."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action": {
                    "type": "STRING",
                    "description": "Action: 'start', 'stop', or 'status'"
                }
            },
            "required": ["action"]
        },
        "handler": dictation_control
    },
    {
        "name": "study_explain",
        "description": (
            "Explains a doubt, math problem, diagram, code, error, or notes visible on the screen "
            "(or a cropped snip image path) in clear, plain, friendly English without raw LaTeX."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "image_path": {
                    "type": "STRING",
                    "description": "Optional path to a snipped crop image; omit to capture the full screen."
                },
                "question": {
                    "type": "STRING",
                    "description": "Optional specific doubt or question about the screen/snip."
                }
            }
        },
        "handler": explain_screen_doubt
    },
    {
        "name": "screen_vision",
        "description": "Captures and visually reads/analyzes what is currently on the user's screen or webcam using AI vision.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "source": {
                    "type": "STRING",
                    "description": "Visual input source: 'screen' or 'camera' (default: 'screen')"
                },
                "question": {
                    "type": "STRING",
                    "description": "What to look for or answer about the screen"
                }
            }
        },
        "handler": screen_vision
    },
    {
        "name": "screen_interact",
        "description": (
            "Looks at the screen and clicks UI elements, types text into fields, presses hotkeys, scrolls, "
            "highlights where to click WITHOUT clicking (Visual Guide Mode), walks through multi-step guides, "
            "or executes complete multi-step UI tasks autonomously in one command (Esc twice cancels)."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action": {
                    "type": "STRING",
                    "description": "Action: 'click', 'double_click', 'right_click', 'type', 'hotkey', 'scroll', 'guide', 'guide_steps', 'auto_task'"
                },
                "target": {
                    "type": "STRING",
                    "description": "Element to click/highlight (e.g. 'Play button', 'Chrome address bar'), or full goal for 'auto_task'/'guide_steps'."
                },
                "text": {
                    "type": "STRING",
                    "description": "Text to type when action is 'type', or optional callout caption for 'guide'."
                },
                "keys": {
                    "type": "STRING",
                    "description": "Key or hotkey combo (e.g. 'ctrl+c', 'enter', 'alt+tab') when action is 'hotkey'"
                },
                "amount": {
                    "type": "INTEGER",
                    "description": "Scroll amount (positive=up, negative=down) when action is 'scroll'"
                },
                "press_enter": {
                    "type": "BOOLEAN",
                    "description": "Press Enter after typing"
                },
                "max_steps": {
                    "type": "INTEGER",
                    "description": "Optional step cap (1-12, default 8) for 'auto_task' and 'guide_steps'."
                }
            },
            "required": ["action"]
        },
        "handler": screen_interact
    }
]
