"""
JARVIS - Voice-Driven Vector Canvas Drawing Engine
Generates instant crisp math primitives (0 ms) and AI-sketched normalized 0-1000 neon polylines
for the transparent Hand-Gesture DesktopOverlay canvas.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import json
import math
import os
import re
from typing import Any, Dict, List, Optional, Tuple

_COLOR_MAP = {
    "cyan": "#00FFFF",
    "blue": "#38BDF8",
    "red": "#FF2A2A",
    "gold": "#FFD700",
    "yellow": "#FFD700",
    "green": "#00FF66",
    "emerald": "#00FF66",
    "purple": "#BF00FF",
    "violet": "#BF00FF",
    "pink": "#FF4DA6",
    "orange": "#FF8C00",
    "white": "#FFFFFF",
}


def resolve_color(name_or_hex: str, default: str = "#00FFFF") -> str:
    raw = str(name_or_hex or "").strip().lower()
    if re.fullmatch(r"#[0-9a-f]{6}", raw):
        return raw.upper()
    for word, hex_col in _COLOR_MAP.items():
        if word in raw:
            return hex_col
    return default


def _circle_pts(cx: float, cy: float, r: float, steps: int = 48) -> List[List[float]]:
    return [[round(cx + r * math.cos(math.tau * i / steps), 1), round(cy + r * math.sin(math.tau * i / steps), 1)]
            for i in range(steps + 1)]


def _ellipse_pts(cx: float, cy: float, rx: float, ry: float, steps: int = 48) -> List[List[float]]:
    return [[round(cx + rx * math.cos(math.tau * i / steps), 1), round(cy + ry * math.sin(math.tau * i / steps), 1)]
            for i in range(steps + 1)]


def _polygon_pts(cx: float, cy: float, r: float, sides: int, rot_deg: float = -90.0) -> List[List[float]]:
    base = math.radians(rot_deg)
    pts = [[round(cx + r * math.cos(base + math.tau * i / sides), 1),
            round(cy + r * math.sin(base + math.tau * i / sides), 1)] for i in range(sides)]
    pts.append(pts[0])
    return pts


def _stroke(pts: List[List[float]], color: str = "#00FFFF", width: int = 5, smooth: bool = False) -> Dict[str, Any]:
    return {"color": color, "width": max(2, min(14, int(width))), "smooth": bool(smooth), "points": pts}


def build_primitive_strokes(description: str, color: str = "#00FFFF") -> Optional[List[Dict[str, Any]]]:
    """Builds exact 0-ms vector strokes for common shapes; returns None for custom AI sketches."""
    low = (description or "").strip().lower()
    c = resolve_color(low, default=color)

    if re.search(r"\bbenzene\b", low):
        return [
            _stroke(_polygon_pts(500, 500, 260, 6, -90), c, 7, smooth=False),
            _stroke(_circle_pts(500, 500, 155, 48), "#FFD700", 5, smooth=False),
        ]
    if re.search(r"\b(?:circle|ring|ball)\b", low):
        return [_stroke(_circle_pts(500, 500, 210), c, 6)]
    if re.search(r"\b(?:square|box)\b", low):
        return [_stroke([[350, 260], [650, 260], [650, 740], [350, 740], [350, 260]], c, 6)]
    if re.search(r"\brectangle\b", low):
        return [_stroke([[260, 320], [740, 320], [740, 680], [260, 680], [260, 320]], c, 6)]
    if re.search(r"\btriangle\b", low):
        return [_stroke(_polygon_pts(500, 540, 250, 3, -90), c, 6)]
    if re.search(r"\b(?:diamond|rhombus)\b", low):
        return [_stroke(_polygon_pts(500, 500, 240, 4, -90), c, 6)]
    if re.search(r"\bpentagon\b", low):
        return [_stroke(_polygon_pts(500, 510, 230, 5, -90), c, 6)]
    if re.search(r"\bhexagon\b", low):
        return [_stroke(_polygon_pts(500, 500, 230, 6, 0), c, 6)]
    if re.search(r"\bstar\b", low):
        pts = []
        for i in range(10):
            ang = math.radians(-90 + i * 36)
            r = 250 if i % 2 == 0 else 105
            pts.append([round(500 + r * math.cos(ang), 1), round(500 + r * math.sin(ang), 1)])
        pts.append(pts[0])
        return [_stroke(pts, c, 6)]
    if re.search(r"\bheart\b", low):
        pts = []
        for i in range(61):
            t = math.tau * i / 60
            hx = 16 * (math.sin(t) ** 3)
            hy = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
            pts.append([round(500 + hx * 13.5, 1), round(510 + hy * 14.5, 1)])
        return [_stroke(pts, resolve_color(low, "#FF2A2A"), 6)]
    if re.search(r"\barrow\b", low):
        return [
            _stroke([[260, 500], [720, 500]], c, 7),
            _stroke([[640, 400], [740, 500], [640, 600]], c, 7),
        ]
    if re.search(r"\binfinity\b", low):
        pts = []
        for i in range(81):
            t = math.tau * i / 80
            denom = 1.0 + math.sin(t) ** 2
            x = (280 * math.cos(t)) / denom
            y = (280 * math.sin(t) * math.cos(t)) / denom
            pts.append([round(500 + x, 1), round(500 + y, 1)])
        return [_stroke(pts, c, 6)]
    if re.search(r"\bspiral\b", low):
        pts = []
        for i in range(120):
            t = i * 0.22
            r = i * 2.2
            pts.append([round(500 + r * math.cos(t), 1), round(500 + r * math.sin(t), 1)])
        return [_stroke(pts, c, 5)]
    if re.search(r"\b(?:house|home)\b", low):
        return [
            _stroke([[360, 460], [640, 460], [640, 760], [360, 760], [360, 460]], c, 6),
            _stroke([[320, 470], [500, 260], [680, 470]], "#FFD700", 6),
            _stroke([[468, 760], [468, 600], [532, 600], [532, 760]], "#00FF66", 5),
            _stroke([[395, 535], [445, 535], [445, 615], [395, 615], [395, 535]], "#38BDF8", 4),
            _stroke([[555, 535], [605, 535], [605, 615], [555, 615], [555, 535]], "#38BDF8", 4),
        ]
    if re.search(r"\b(?:smiley|smile|happy face)\b", low):
        smile = [[round(500 + 110 * math.cos(math.radians(a)), 1), round(525 + 110 * math.sin(math.radians(a)), 1)]
                 for a in range(25, 156, 8)]
        return [
            _stroke(_circle_pts(500, 500, 230, 48), resolve_color(low, "#FFD700"), 6),
            _stroke(_circle_pts(425, 420, 20, 18), resolve_color(low, "#FFD700"), 5),
            _stroke(_circle_pts(575, 420, 20, 18), resolve_color(low, "#FFD700"), 5),
            _stroke(smile, resolve_color(low, "#FFD700"), 6),
        ]
    if re.search(r"\b(?:axes|graph|coordinate|xy)\b", low):
        return [
            _stroke([[220, 500], [780, 500]], c, 5),
            _stroke([[755, 470], [785, 500], [755, 530]], c, 5),
            _stroke([[500, 780], [500, 220]], c, 5),
            _stroke([[470, 250], [500, 215], [530, 250]], c, 5),
        ]
    if re.search(r"\bgrid\b", low):
        strokes = []
        for x in range(300, 701, 80):
            strokes.append(_stroke([[x, 260], [x, 740]], c, 3))
        for y in range(260, 741, 80):
            strokes.append(_stroke([[300, y], [700, y]], c, 3))
        return strokes
    if re.search(r"\b(?:check|tick)\b", low):
        return [_stroke([[330, 520], [450, 660], [690, 340]], resolve_color(low, "#00FF66"), 8)]
    if re.search(r"\bsun\b", low):
        sun_col = resolve_color(low, "#FFD700")
        strokes = [_stroke(_circle_pts(500, 500, 115, 36), sun_col, 6)]
        for i in range(12):
            ang = math.radians(i * 30)
            strokes.append(_stroke([
                [round(500 + 145 * math.cos(ang), 1), round(500 + 145 * math.sin(ang), 1)],
                [round(500 + 230 * math.cos(ang), 1), round(500 + 230 * math.sin(ang), 1)],
            ], sun_col, 5))
        return strokes
    if re.search(r"\bline\b", low):
        return [_stroke([[260, 500], [740, 500]], c, 6)]
    return None


def _sanitize_strokes(raw_strokes: Any, default_color: str = "#00FFFF") -> List[Dict[str, Any]]:
    if not isinstance(raw_strokes, list):
        return []
    out: List[Dict[str, Any]] = []
    for item in raw_strokes[:30]:
        if not isinstance(item, dict):
            continue
        pts_raw = item.get("points")
        if not isinstance(pts_raw, list) or len(pts_raw) < 2:
            continue
        clean_pts: List[List[float]] = []
        for p in pts_raw[:80]:
            if isinstance(p, (list, tuple)) and len(p) >= 2:
                try:
                    x, y = float(p[0]), float(p[1])
                    if math.isfinite(x) and math.isfinite(y):
                        clean_pts.append([round(max(40.0, min(960.0, x)), 1), round(max(60.0, min(940.0, y)), 1)])
                except (TypeError, ValueError):
                    continue
        if len(clean_pts) >= 2:
            col = resolve_color(str(item.get("color") or ""), default=default_color)
            try:
                width = max(3, min(12, int(item.get("width") or 5)))
            except (TypeError, ValueError):
                width = 5
            out.append({"color": col, "width": width, "points": clean_pts})
    return out


def generate_ai_strokes(description: str, color: str = "#00FFFF") -> Tuple[List[Dict[str, Any]], str]:
    """Generates clean normalized 0..1000 polyline strokes via Gemini for any custom drawing."""
    from config import load_config

    api_key = (load_config().get("providers") or {}).get("gemini_api_key") or os.environ.get("GEMINI_API_KEY", "")
    if not api_key:
        return [], "Add your Gemini API key in Settings to draw custom sketches."

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=15000))
        prompt = (
            f"Create a clean, recognizable minimalist neon line-art vector drawing of: '{description}'.\n"
            "Use normalized coordinates in a 1:1 square [150, 850] (centered around 500, 500) — the renderer keeps exact square proportions.\n"
            "Rules:\n"
            "- Max 18 strokes, max 40 points per stroke.\n"
            "- Allowed neon hex colors: #00FFFF, #FFD700, #00FF66, #FF2A2A, #BF00FF, #38BDF8, #FFFFFF.\n"
            "- Return ONLY valid JSON in this exact format:\n"
            '{"strokes": [{"color": "#00FFFF", "width": 5, "points": [[x, y], [x, y], ...]}]}'
        )
        # Fast lite models first to avoid 14s+ 504 timeouts observed on heavier flash models.
        for model_name in ("gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-3.5-flash", "gemini-3.6-flash"):
            try:
                cfg_kw: Dict[str, Any] = {"temperature": 0.4, "max_output_tokens": 2048}
                if "lite" not in model_name:
                    cfg_kw["thinking_config"] = types.ThinkingConfig(thinking_budget=0)
                res = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(**cfg_kw),
                )
                raw = (res.text or "").strip()
                pos = raw.find("{")
                if pos == -1:
                    continue
                obj, _end = json.JSONDecoder().raw_decode(raw, pos)
                strokes = _sanitize_strokes(obj.get("strokes"), default_color=color)
                if strokes:
                    return strokes, ""
            except Exception as exc:
                print(f"[CanvasDraw] Model {model_name} failed: {exc}")
                continue
        return [], "Couldn't generate vector strokes for that sketch."
    except Exception as exc:
        return [], f"Vector drawing error: {exc}"


def get_strokes_for_prompt(description: str, color: str = "#00FFFF") -> Tuple[List[Dict[str, Any]], str, str]:
    """Returns (strokes, source_label, error). source_label is 'math' or 'ai'."""
    chosen_color = resolve_color(color, "#00FFFF")
    primitive = build_primitive_strokes(description, color=chosen_color)
    if primitive:
        return primitive, "math", ""
    ai_strokes, err = generate_ai_strokes(description, color=chosen_color)
    return ai_strokes, "ai", err
