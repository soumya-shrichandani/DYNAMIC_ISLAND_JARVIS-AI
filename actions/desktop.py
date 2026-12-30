#desktop.py
import os
import sys
import json
import shutil
import subprocess
import time
import uuid
import platform
from pathlib import Path
from datetime import datetime

from config import get_desktop_dir as _get_desktop
from core import outcome, safe_http
from core.undo_system import GLOBAL_UNDO

_WIN_HIDE: dict = (
    {"creationflags": subprocess.CREATE_NO_WINDOW}
    if platform.system() == "Windows" else {}
)

# pyautogui is gone from this file along with the generated-code sandbox that
# was the only thing using it — see the note below. Nothing here drives the
# mouse or the keyboard any more; that is computer_control's job.

_OS = platform.system()  # "Windows" | "Darwin" | "Linux"


def _get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


# Only typed actions remain: wallpaper management and desktop file organization.
# An action this file does not recognise returns a failure listing the supported actions.


_ACTIONS = ("wallpaper", "wallpaper_url", "current_wallpaper",
            "organize", "clean", "list", "stats")


def _unknown(said: str) -> str:
    """An action this file does not have, answered with the ones it does.

    Spelling tolerance rather than a second model call: `difflib` matches
    "organise" to "organize" and "wallpapers" to "wallpaper" in microseconds.
    """
    import difflib
    guess = difflib.get_close_matches(said.lower().strip(), _ACTIONS, n=1, cutoff=0.6)
    if guess:
        return outcome.ask(
            "desktop_control",
            f"'{said}' is not a desktop action - did you mean '{guess[0]}'?",
            said=said,
        )
    return outcome.failed(
        "desktop_control",
        f"'{said}' is not something this tool does. It handles only: "
        f"{', '.join(_ACTIONS)}. For typing or clicking use screen_interact; "
        f"for files use file_controller",
        said=said,
    ) if said else outcome.failed(
        "desktop_control",
        f"no action was given - choose one of: {', '.join(_ACTIONS)}",
    )


# ─────────────────────────────────────────────────────────────────────────────
#  Wallpaper
# ─────────────────────────────────────────────────────────────────────────────
#  WHY IT FAILED NOW AND THEN
#      Not one bug but four, each intermittent on its own. Windows writes the
#      wallpaper to the registry after the call has returned, so reading it
#      back at once often saw the OLD value, and a change that had worked was
#      reported as unconfirmed. PNG and WEBP went through a temp BMP, so the
#      name read back never matched the name that was set. A downloaded
#      picture was deleted right after being set, which on macOS and Linux
#      takes the wallpaper away at the next login. And the macOS and Linux
#      branches threw away every exit code, so a refusal looked like success.
_WIN_NATIVE = {".bmp", ".dib", ".jpg", ".jpeg", ".jfif",
               ".png", ".gif", ".tif", ".tiff"}

_MAX_DOWNLOAD = 40 * 1024 * 1024        # a wallpaper, not a film


def _keep_dir() -> Path:
    """Where a downloaded or converted wallpaper is kept — permanently.

    This used to be `tempfile.mktemp()`, and the file was deleted the moment
    the wallpaper had been set. On Windows that survives by accident, because
    the shell transcodes the picture into a cache of its own; on macOS and
    Linux the desktop holds the path itself, so deleting the file takes the
    wallpaper away with it at the next login. A wallpaper is a file the system
    needs for as long as it remains the wallpaper.

    It lands beside the user's pictures rather than in the project, so it is
    somewhere they would look.
    """
    pictures = Path.home() / "Pictures"
    if _OS == "Linux":
        xdg = os.environ.get("XDG_PICTURES_DIR", "")
        if xdg and Path(xdg).is_dir():
            pictures = Path(xdg)
    base = pictures if pictures.is_dir() else _get_base_dir() / "config"
    keep = base / "Jarvis Wallpapers"
    keep.mkdir(parents=True, exist_ok=True)
    return keep


def _transcoded() -> Path:
    """Windows' own copy of the current wallpaper. Its timestamp is evidence."""
    return (Path(os.environ.get("APPDATA", Path.home() / "AppData/Roaming"))
            / "Microsoft" / "Windows" / "Themes" / "TranscodedWallpaper")


def _prepare(path: Path) -> tuple[Path | None, str]:
    """The same picture in a format this platform's wallpaper setter accepts.

    Only the formats Windows genuinely cannot read are converted. The old code
    converted every PNG as well, which was unnecessary — Windows has taken PNG
    since 7 — and actively harmful: the converted copy went to a temp file, so
    the registry ended up pointing at a name the user had never heard of, and
    the read-back check then compared two unrelated file names and reported a
    successful change as unverified.
    """
    if _OS != "Windows" or path.suffix.lower() in _WIN_NATIVE:
        return path, ""
    try:
        from PIL import Image
    except ImportError:
        return None, (f"Windows cannot use a {path.suffix} image as a wallpaper "
                      f"and Pillow is not installed to convert it - "
                      f"run: pip install pillow")
    try:
        target = _keep_dir() / f"{path.stem}-{uuid.uuid4().hex[:8]}.jpg"
        with Image.open(path) as img:
            img.convert("RGB").save(target, "JPEG", quality=95)
        return target, ""
    except Exception as e:                                  # noqa: BLE001
        return None, f"the {path.suffix} image could not be converted: {e}"


def _read_current() -> str:
    """The wallpaper this desktop reports, as a bare path, or ''.

    Separate from `get_current_wallpaper()` on purpose. That one writes a
    sentence for the user and this one is read by code; the verification below
    used to pull the path back out of the sentence with `split(":", 1)`, which
    is a string parse standing between the tool and the truth.
    """
    try:
        if _OS == "Windows":
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Control Panel\Desktop") as key:
                val, _ = winreg.QueryValueEx(key, "Wallpaper")
            return str(val or "").strip()

        if _OS == "Darwin":
            result = subprocess.run(
                ["osascript", "-e",
                 'tell application "System Events" to get picture of desktop 1'],
                capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=10,
            )
            return result.stdout.strip() if result.returncode == 0 else ""

        env = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
        if "gnome" in env or "unity" in env or "cinnamon" in env:
            schema = ("org.cinnamon.desktop.background" if "cinnamon" in env
                      else "org.gnome.desktop.background")
            result = subprocess.run(
                ["gsettings", "get", schema, "picture-uri"],
                capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=10,
            )
            if result.returncode != 0:
                return ""
            raw = result.stdout.strip().strip("'\"")
            return _clean_path(raw)
        if "xfce" in env:
            result = subprocess.run(
                ["xfconf-query", "-c", "xfce4-desktop", "-p",
                 "/backdrop/screen0/monitor0/workspace0/last-image"],
                capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=10,
            )
            return result.stdout.strip() if result.returncode == 0 else ""
        return ""
    except Exception:                                       # noqa: BLE001
        return ""


def _apply(path: Path) -> str:
    """Hand the picture to the platform. '' means it was accepted.

    Every branch used to throw its result away — `capture_output=True` with
    nothing reading it — so a refusal looked exactly like a success. macOS is
    the case that matters most: System Events needs Automation permission, and
    without it osascript fails with a message that was being discarded.
    """
    try:
        if _OS == "Windows":
            import ctypes
            user32 = ctypes.windll.user32
            user32.SystemParametersInfoW.restype = ctypes.c_bool
            user32.SystemParametersInfoW.argtypes = [
                ctypes.c_uint, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_uint
            ]
            # SPI_SETDESKWALLPAPER, then write it to the profile and broadcast.
            ok = user32.SystemParametersInfoW(20, 0, str(path), 0x01 | 0x02)
            if not ok:
                code = ctypes.GetLastError()
                return f"Windows refused the image ({ctypes.WinError(code).strerror})"
            return ""

        if _OS == "Darwin":
            result = subprocess.run(
                [
                    "osascript",
                    "-e", "on run argv",
                    "-e", 'tell application "System Events" to tell every desktop to set picture to POSIX file (item 1 of argv)',
                    "-e", "end run",
                    str(path),
                ],
                capture_output=True, text=True,
                encoding="utf-8", errors="replace",
                timeout=20,
            )
            if result.returncode != 0:
                detail = (result.stderr or "").strip().splitlines()
                hint = detail[-1] if detail else "osascript refused the request"
                if "not allowed" in hint.lower() or "-1743" in hint:
                    hint = ("macOS has not granted this app permission to "
                            "control System Events - System Settings, Privacy "
                            "& Security, Automation")
                return hint
            return ""

        env = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
        uri = path.as_uri()

        def _run(cmd: list[str]) -> str:
            done = subprocess.run(cmd, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=20)
            if done.returncode != 0:
                return ((done.stderr or done.stdout or "").strip()
                        or f"{cmd[0]} exited {done.returncode}")
            return ""

        if "gnome" in env or "unity" in env or "cinnamon" in env:
            schema = ("org.cinnamon.desktop.background" if "cinnamon" in env
                      else "org.gnome.desktop.background")
            err = _run(["gsettings", "set", schema, "picture-uri", uri])
            if err:
                return err
            # Dark mode has its own key since GNOME 42 and a desktop that only
            # gets the light one changes back the moment the theme flips.
            _run(["gsettings", "set", schema, "picture-uri-dark", uri])
            return ""

        if "kde" in env:
            encoded_uri = json.dumps(uri)
            script = f"""
var allDesktops = desktops();
for (var i = 0; i < allDesktops.length; i++) {{
    d = allDesktops[i];
    d.wallpaperPlugin = "org.kde.image";
    d.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    d.writeConfig("Image", {encoded_uri});
}}
"""
            for tool in ("qdbus", "qdbus6", "qdbus-qt6"):
                if not shutil.which(tool):
                    continue
                err = _run([tool, "org.kde.plasmashell", "/PlasmaShell",
                            "org.kde.PlasmaShell.evaluateScript", script])
                if not err:
                    return ""
            return "Plasma would not accept the wallpaper through qdbus"

        if "xfce" in env:
            return _run(["xfconf-query", "-c", "xfce4-desktop", "-p",
                         "/backdrop/screen0/monitor0/workspace0/last-image",
                         "-s", str(path)])

        if shutil.which("feh"):
            return _run(["feh", "--bg-scale", str(path)])
        return (f"this desktop ({env or 'unknown'}) has no wallpaper setter I "
                f"can drive - installing 'feh' would give me one")

    except FileNotFoundError as e:
        return f"the tool needed to set the wallpaper is not installed: {e}"
    except subprocess.TimeoutExpired:
        return "the desktop did not answer within 20 seconds"
    except Exception as e:                                  # noqa: BLE001
        return f"{type(e).__name__}: {e}"


def _verify(expected: Path, since: float) -> bool | None:
    """Did the wallpaper actually change? True, False, or None for unknowable.

    THE RACE THIS EXISTS FOR
        The old check read the wallpaper back the instant after setting it and
        compared names. Windows writes that registry value on its own schedule
        — the broadcast returns before the write lands — so a change that had
        worked perfectly was frequently reported as `unverified`, which the
        model then relays as "I asked and cannot confirm it". The user is
        looking straight at the new wallpaper while being told that.

        So it polls instead of sampling once. And where Windows reports its own
        transcoded cache rather than the path it was given, the timestamp on
        that cache answers the question just as well: it is rewritten every
        time the wallpaper changes.
    """
    deadline = time.monotonic() + 2.5
    reported = ""
    while True:
        reported = _read_current()
        if reported:
            try:
                if Path(reported).resolve() == expected.resolve():
                    return True
            except Exception:                               # noqa: BLE001
                pass
            if Path(reported).name.lower() == expected.name.lower():
                return True
        if _OS == "Windows":
            try:
                cache = _transcoded()
                if cache.exists() and cache.stat().st_mtime >= since - 1.0:
                    return True
            except OSError:
                pass
        if time.monotonic() >= deadline:
            break
        time.sleep(0.15)
    return False if reported else None


def _clean_path(text: str) -> str:
    """A path as the model or a desktop setting hands it over, made usable.

    Quotes around it, `~`, and a `file://` URI - GNOME reports its wallpaper as
    one, and on Windows `file:///C:/x.jpg` has to lose its leading slash.
    """
    from urllib.parse import unquote, urlparse
    raw = str(text or "").strip().strip('"').strip("'").strip()
    if raw.lower().startswith("file://"):
        raw = unquote(urlparse(raw).path)
        if _OS == "Windows" and len(raw) > 2 and raw[0] == "/" and raw[2] == ":":
            raw = raw[1:]
    return os.path.expanduser(raw)


def set_wallpaper(image_path: str) -> str:
    """Set the wallpaper, then READ IT BACK before saying it worked.

    Nothing underneath reports more than "your request was accepted": Windows
    returns a bool, osascript exits 0 whether or not the picture changed, and
    `feh` succeeds on a file the compositor then ignores. A wallpaper that did
    not change is also the one failure the user can see from across the room,
    so this is checked rather than claimed.
    """
    raw = _clean_path(image_path)
    if not raw:
        return outcome.ask("set_wallpaper", "which picture should I use?")
    path = Path(raw)
    if not path.is_file():
        return outcome.failed(
            "set_wallpaper",
            f"there is no file at '{raw}'. If the exact path is not known, "
            f"find the picture with file_controller (action='find') and call "
            f"again with the path it returns", path=raw)
    if path.suffix.lower() not in _IMAGE_EXTS:
        return outcome.failed("set_wallpaper",
                              f"'{path.name}' is not an image file", path=raw)
    path = path.resolve()

    prepared, problem = _prepare(path)
    if prepared is None:
        return outcome.failed("set_wallpaper", problem, image=path.name)

    previous = _read_current()
    since = time.time()
    err = _apply(prepared)
    if err:
        return outcome.failed("set_wallpaper", err, image=path.name)

    # Registered whether or not the change can be confirmed: if it DID happen,
    # the user must be able to take it back, and an undo that restores the
    # wallpaper that is already showing costs nothing.
    if previous and Path(previous).exists():
        old = Path(previous)
        GLOBAL_UNDO.push(
            "wallpaper",
            f"wallpaper -> {path.name}",
            lambda o=old: (not _apply(o)),
        )

    verdict = _verify(prepared, since)
    if verdict is True:
        return outcome.done("set_wallpaper", image=path.name, verified=True)
    if verdict is None:
        return outcome.unverified(
            "set_wallpaper",
            "this desktop does not report which wallpaper it is using, so the "
            "change could not be read back",
            image=path.name)
    return outcome.unverified(
        "set_wallpaper",
        f"the desktop still reports '{Path(_read_current()).name}' - it may "
        f"need a moment, or this environment may not have accepted it",
        image=path.name)


_IMAGE_EXTS = {".jpg", ".jpeg", ".jfif", ".png", ".bmp", ".webp", ".gif",
               ".tif", ".tiff", ".avif", ".heic"}


def _sniff_extension(head: bytes, content_type: str) -> str:
    """The format of downloaded bytes, from the bytes. The URL is not evidence:
    many image services end in an id or a query string."""
    for signature, ext in ((b"\xff\xd8\xff", ".jpg"), (b"\x89PNG", ".png"),
                           (b"GIF8", ".gif"), (b"BM", ".bmp")):
        if head.startswith(signature):
            return ext
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return ".webp"
    subtype = content_type.split("/")[-1].split(";")[0].strip().lower()
    return {"jpeg": ".jpg", "png": ".png", "gif": ".gif", "bmp": ".bmp",
            "webp": ".webp"}.get(subtype, "")


def set_wallpaper_from_url(url: str) -> str:
    """Download the picture safely (SSRF-protected), keep it permanently, then set it."""
    address = str(url or "").strip()
    if not safe_http.is_http_url(address):
        return outcome.failed("set_wallpaper", "that is not a valid http/https web address",
                              url=address)
    try:
        data, content_type, _final = safe_http.safe_fetch(
            address,
            max_bytes=_MAX_DOWNLOAD,
            timeout_s=25.0,
            headers={"Accept": "image/*,*/*"},
        )
    except Exception as e:                                  # noqa: BLE001
        return outcome.failed("set_wallpaper",
                              f"the image could not be downloaded: {e}",
                              url=address)
    if len(data) > _MAX_DOWNLOAD:
        return outcome.failed("set_wallpaper", "that file is larger than 40 MB",
                              url=address)
    ext = _sniff_extension(data[:16], content_type)
    if not ext:
        return outcome.failed("set_wallpaper",
                              f"what came back is not an image "
                              f"({content_type or 'unknown type'})", url=address)

    target = _keep_dir() / f"wallpaper-{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:8]}{ext}"
    try:
        target.write_bytes(data)
    except OSError as e:
        return outcome.failed("set_wallpaper",
                              f"the image could not be saved: {e}", url=address)
    return set_wallpaper(str(target))


def get_current_wallpaper() -> str:
    reading = _read_current()
    if reading:
        return f"Current wallpaper: {reading}"
    return ("This desktop does not report which wallpaper it is using, so I "
            "cannot tell you the file name.")


FILE_TYPE_MAP = {
    "Images":      {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg", ".ico", ".heic"},
    "Documents":   {".pdf", ".doc", ".docx", ".txt", ".xls", ".xlsx",
                    ".ppt", ".pptx", ".csv", ".odt", ".ods", ".odp"},
    "Videos":      {".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm", ".m4v"},
    "Music":       {".mp3", ".wav", ".flac", ".aac", ".ogg", ".wma", ".m4a"},
    "Archives":    {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz"},
    "Code":        {".py", ".js", ".ts", ".html", ".css", ".json", ".xml",
                    ".cpp", ".java", ".cs", ".go", ".rs", ".php"},
    "Executables": {".exe", ".msi", ".bat", ".cmd", ".sh", ".appimage", ".deb", ".rpm"},
}

_SKIP_EXTENSIONS = {
    "Windows": {".lnk", ".url"},
    "Darwin":  {".webloc"},
    "Linux":   {".desktop"},
}


def organize_desktop(mode: str = "by_type") -> str:
    desktop       = _get_desktop()
    skip_exts     = _SKIP_EXTENSIONS.get(_OS, set())
    moved, skipped = [], []

    for item in desktop.iterdir():
        if item.is_dir() or item.name.startswith("."):
            continue
        if item.suffix.lower() in skip_exts:
            continue

        if mode == "by_date":
            mtime       = datetime.fromtimestamp(item.stat().st_mtime)
            folder_name = mtime.strftime("%Y-%m")
        else:
            ext         = item.suffix.lower()
            folder_name = "Others"
            for folder, exts in FILE_TYPE_MAP.items():
                if ext in exts:
                    folder_name = folder
                    break

        target_dir = desktop / folder_name
        target_dir.mkdir(exist_ok=True)
        new_path = target_dir / item.name

        if new_path.exists():
            skipped.append(item.name)
            continue

        shutil.move(str(item), str(new_path))
        moved.append(f"{item.name} → {folder_name}/")

    result = f"Desktop organized ({mode}): {len(moved)} files moved."
    if moved:
        result += "\n" + "\n".join(moved[:8])
        if len(moved) > 8:
            result += f"\n... and {len(moved) - 8} more."
    if skipped:
        result += f"\n{len(skipped)} file(s) skipped (name conflict)."
    return result


def list_desktop() -> str:
    desktop = _get_desktop()
    items   = []
    for item in sorted(desktop.iterdir()):
        if item.name.startswith("."):
            continue
        if item.is_dir():
            try:
                count = len(list(item.iterdir()))
            except PermissionError:
                count = "?"
            items.append(f"📁 {item.name}/ ({count} items)")
        else:
            size     = item.stat().st_size
            size_str = (
                f"{size / 1024:.1f} KB" if size < 1024 * 1024
                else f"{size / 1024 / 1024:.1f} MB"
            )
            items.append(f"📄 {item.name} ({size_str})")

    if not items:
        return "Desktop is empty."
    return f"Desktop ({len(items)} items):\n" + "\n".join(items)


def clean_desktop() -> str:
    desktop     = _get_desktop()
    skip_exts   = _SKIP_EXTENSIONS.get(_OS, set())
    today       = datetime.now().strftime("%Y-%m-%d")
    archive_dir = desktop / f"Desktop Archive {today}"
    archive_dir.mkdir(exist_ok=True)

    moved = 0
    for item in desktop.iterdir():
        if item.is_dir() or item.name.startswith("."):
            continue
        if item.suffix.lower() in skip_exts:
            continue
        new_path = archive_dir / item.name
        if not new_path.exists():
            shutil.move(str(item), str(new_path))
            moved += 1

    return f"Desktop cleaned: {moved} files archived to '{archive_dir.name}'."


def get_desktop_stats() -> str:
    desktop    = _get_desktop()
    files: list[Path] = []
    folders: list[Path] = []
    for item in desktop.iterdir():
        if item.is_file():
            files.append(item)
        elif item.is_dir():
            folders.append(item)
    total_size = 0
    for f in files:
        try:
            total_size += f.stat().st_size
        except OSError:
            pass
    size_str   = (
        f"{total_size / 1024:.1f} KB" if total_size < 1024 * 1024
        else f"{total_size / 1024 / 1024:.1f} MB"
    )
    return (
        f"Desktop stats ({_OS}):\n"
        f"  Files   : {len(files)}\n"
        f"  Folders : {len(folders)}\n"
        f"  Size    : {size_str}\n"
        f"  Path    : {desktop}"
    )

def desktop_control(
    parameters: dict = None,
    response=None,
    player=None,
    session_memory=None,
) -> str:
    """
    parameters:
        action : wallpaper | wallpaper_url | current_wallpaper |
                 organize  | clean | list | stats |
                 task (AI-powered)
        path   : image path for 'wallpaper'
        url    : image URL for 'wallpaper_url'
        mode   : 'by_type' or 'by_date' for 'organize'
        task   : natural language description for AI-powered actions
    """
    params = parameters or {}
    action = params.get("action", "").lower().strip()
    task   = params.get("task", "").strip()

    if player:
        print(f"[Desktop] {action}")             # terminal, not the HUD

    def _first(*keys: str) -> str:
        """The first of these parameters the model actually filled in.

        The schema says `path`, and a model under a tool budget — or one that
        has just read `generate_image`'s answer — regularly says `image` or
        `file` instead. Reading all of them costs a dict lookup and removes a
        failure the user experiences as "it just does not work sometimes".
        """
        for key in keys:
            value = str(params.get(key) or "").strip()
            if value:
                return value
        return ""

    try:
        if action == "wallpaper":
            asked = _first("path", "image", "file", "source", "name")
            # A web address sent to the wrong action is the model's commonest
            # slip here, and the two actions differ by one word.
            if asked.lower().startswith(("http://", "https://")):
                return set_wallpaper_from_url(asked)
            return set_wallpaper(asked)

        elif action == "wallpaper_url":
            asked = _first("url", "link", "path", "image", "source")
            if not asked:
                return outcome.failed("desktop_control",
                                      "no image URL was given", wanted=action)
            if not asked.lower().startswith(("http://", "https://")):
                return set_wallpaper(asked)
            return set_wallpaper_from_url(asked)

        elif action == "current_wallpaper":
            return get_current_wallpaper()

        elif action == "organize":
            return organize_desktop(params.get("mode", "by_type"))

        elif action == "clean":
            return clean_desktop()

        elif action == "list":
            return list_desktop()

        elif action == "stats":
            return get_desktop_stats()

        return _unknown(action or params.get("task", ""))

    except Exception as e:
        print(f"[Desktop] Error: {e}")
        return f"Desktop control error: {e}"


# ── Tool declaration (auto-discovered by core/action_registry.py) ─────────────
TOOL = {
    "name": "desktop_control",
    "description": (
        "Controls the DESKTOP itself: the wallpaper, and tidying the files on "
        "it. Actions: wallpaper (needs 'path') | wallpaper_url (needs 'url') | "
        "current_wallpaper | organize (needs 'mode': by_type or by_date) | "
        "clean | list | stats. "
        "For 'wallpaper', 'path' must be the real path of an existing image; "
        "if you do not have it, find the file with file_controller action='find' first. "
        "The change is reversible, so set it without asking first. "
        "For opening applications use app_launcher; for clicking or typing on screen "
        "use screen_interact; for reading, moving or deleting files use file_controller. "
        "Read the status it returns: 'done' was confirmed, 'unverified' means "
        "it was requested and could not be checked, and 'ask' means nothing happened yet."
    ),
    "brief": (
        "Desktop wallpaper and desktop-file tidying. Actions: wallpaper "
        "(path) | wallpaper_url (url) | current_wallpaper | organize (mode) | "
        "clean | list | stats."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "wallpaper | wallpaper_url | current_wallpaper | organize | clean | list | stats",
                "enum": ["wallpaper", "wallpaper_url", "current_wallpaper",
                         "organize", "clean", "list", "stats"]
            },
            "path": {
                "type": "STRING",
                "description": (
                    "For action='wallpaper': full path of the image file. "
                    "'~' works, e.g. '~/Pictures/x.jpg'."
                )
            },
            "url": {
                "type": "STRING",
                "description": "Image URL, for action='wallpaper_url'"
            },
            "mode": {
                "type": "STRING",
                "description": "by_type or by_date, for action='organize'"
            }
        },
        "required": [
            "action"
        ]
    },
    "handler": desktop_control,
}
