"""
JARVIS - Desktop Shortcut Creator
Generates a crisp vector-styled JARVIS icon and places a silent-launch
Windows Desktop shortcut pointing to Dynamic Island Edition (pythonw.exe).

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import math
import os
import subprocess
import sys
from pathlib import Path

from config import get_desktop_dir


def generate_jarvis_icon(icon_path: Path) -> bool:
    """Renders a sharp cyan obsidian Arc-Reactor icon (.ico) with Pillow."""
    try:
        from PIL import Image, ImageDraw

        size = 256
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)

        d.rounded_rectangle([12, 12, 244, 244], radius=56, fill=(7, 13, 22, 255), outline=(0, 243, 255, 220), width=8)
        d.ellipse([48, 48, 208, 208], outline=(0, 243, 255, 110), width=6)
        d.ellipse([68, 68, 188, 188], fill=(10, 26, 40, 255), outline=(0, 243, 255, 255), width=8)
        d.ellipse([96, 96, 160, 160], fill=(0, 243, 255, 255))
        d.ellipse([112, 112, 144, 144], fill=(225, 252, 255, 255))

        for k in range(6):
            ang = math.radians(k * 60)
            x1 = 128 + 46 * math.cos(ang)
            y1 = 128 + 46 * math.sin(ang)
            x2 = 128 + 64 * math.cos(ang)
            y2 = 128 + 64 * math.sin(ang)
            d.line([(x1, y1), (x2, y2)], fill=(7, 13, 22, 255), width=6)

        icon_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(str(icon_path), format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
        return True
    except Exception as exc:
        print(f"[Shortcut] Icon generation error: {exc}")
        return False


def create_desktop_shortcut(name: str = "JARVIS", force_regen_icon: bool = False) -> tuple[bool, str]:
    """Creates (or updates) a silent-launch Desktop shortcut on Windows safely via env vars."""
    if sys.platform != "win32":
        return False, "Desktop shortcut creation is currently supported on Windows only."

    base_dir = Path(__file__).resolve().parent
    main_py = base_dir / "main.py"
    if not main_py.exists():
        return False, f"main.py not found at {main_py}"

    icon_path = base_dir / "assets" / "jarvis_icon.ico"
    if force_regen_icon or not icon_path.exists():
        generate_jarvis_icon(icon_path)

    py_exe = Path(sys.executable)
    pythonw = py_exe.parent / "pythonw.exe"
    target_exe = str(pythonw if pythonw.exists() else py_exe)

    desktop = get_desktop_dir()
    desktop.mkdir(parents=True, exist_ok=True)
    safe_name = "".join(ch for ch in name if ch not in r'<>:"/\|?*').strip() or "JARVIS"
    lnk_path = desktop / f"{safe_name}.lnk"

    # Pass all paths through environment variables so special chars (quotes, spaces, $) cannot inject.
    ps_script = (
        "$WshShell = New-Object -ComObject WScript.Shell; "
        "$Shortcut = $WshShell.CreateShortcut($env:J_LNK); "
        "$Shortcut.TargetPath = $env:J_TARGET; "
        "$Shortcut.Arguments = '\"' + $env:J_MAIN + '\"'; "
        "$Shortcut.WorkingDirectory = $env:J_WORKDIR; "
        "if (Test-Path -LiteralPath $env:J_ICON) { $Shortcut.IconLocation = $env:J_ICON + ',0' }; "
        "$Shortcut.Description = 'JARVIS Dynamic Island AI Assistant'; "
        "$Shortcut.Save()"
    )
    env = os.environ.copy()
    env.update({
        "J_LNK": str(lnk_path),
        "J_TARGET": target_exe,
        "J_MAIN": str(main_py),
        "J_WORKDIR": str(base_dir),
        "J_ICON": str(icon_path),
    })
    try:
        cflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            creationflags=cflags,
        )
        if res.returncode == 0 and lnk_path.exists():
            return True, f"Desktop shortcut created at {lnk_path}"
        return False, (res.stderr.strip() or res.stdout.strip() or f"Shortcut creation exited with code {res.returncode}")
    except subprocess.TimeoutExpired:
        return False, "Shortcut creation timed out."
    except Exception as exc:
        return False, f"Shortcut error: {exc}"


if __name__ == "__main__":
    ok, msg = create_desktop_shortcut()
    print(msg)
    sys.exit(0 if ok else 1)
