"""
JARVIS - Fast File Intelligence & Commander Engine
Lightning-fast file location across Desktop, Documents, Downloads, and user directories.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import glob
import os
import platform
import shutil
import subprocess
from pathlib import Path
from typing import List, Optional

from config import get_desktop_dir, get_user_name
from core.action_registry import ToolExecutionResult
from core.safety_gate import GLOBAL_SAFETY_GATE
from core.undo_system import GLOBAL_UNDO

try:
    from send2trash import send2trash
    HAVE_TRASH = True
except ImportError:
    HAVE_TRASH = False

_SYS = platform.system()

IGNORE_DIRS = {
    "node_modules", ".git", ".vscode", "venv", ".venv", "appdata",
    "site-packages", "__pycache__", "$recycle.bin", "system volume information",
    "windows", "program files", "program files (x86)",
}


def _is_protected_delete_target(target: Path) -> bool:
    """Protects drive roots, home root, OS directories, and top-level user folders."""
    resolved = target.resolve()
    if resolved == resolved.parent:
        return True
    home = Path.home().resolve()
    protected = {
        home,
        get_desktop_dir().resolve(),
        home / "Downloads",
        home / "Documents",
        home / "Pictures",
        home / "Music",
        home / "Videos",
    }
    if resolved in protected:
        return True
    low = str(resolved).replace("\\", "/").lower()
    sys_root = os.environ.get("SystemRoot", r"C:\Windows").replace("\\", "/").lower()
    pf = os.environ.get("ProgramFiles", "").replace("\\", "/").lower()
    pf86 = os.environ.get("ProgramFiles(x86)", "").replace("\\", "/").lower()
    for prefix in (sys_root, pf, pf86, "/etc", "/bin", "/sbin", "/usr", "/boot", "/root", "/system"):
        if prefix and (low == prefix or low.startswith(prefix.rstrip("/") + "/")):
            return True
    return False


def _search_files_fast(query: str, root_dir: Optional[Path] = None, max_results: int = 6) -> List[Path]:
    """Fast prioritized search across key user locations (escapes glob metacharacters)."""
    clean = str(query or "").strip().lower()
    if not clean:
        return []
    matches: List[Path] = []
    home = Path.home()

    if root_dir:
        search_phases = [[root_dir]]
    else:
        search_phases = [
            [get_desktop_dir(), home / "Downloads", home / "Documents"],
            [home / "Pictures", home / "Videos", home / "Projects"],
        ]

    esc = glob.escape(clean)
    for phase in search_phases:
        for fdir in phase:
            if not fdir or not fdir.exists():
                continue
            try:
                for item in fdir.rglob(f"*{esc}*"):
                    if any(part.lower() in IGNORE_DIRS or part.startswith(".") for part in item.parts):
                        continue
                    matches.append(item)
                    if len(matches) >= max_results:
                        return matches
            except Exception:
                continue
        if matches:
            return matches

    return matches


def _read_document_content(file_path: Path, max_chars: int = 4000) -> str:
    ext = file_path.suffix.lower()
    if ext in (".txt", ".py", ".md", ".json", ".csv", ".log", ".yaml", ".yml", ".ini", ".cfg", ".html", ".js", ".css", ".xml"):
        try:
            with open(file_path, "r", encoding="utf-8", errors="replace") as fh:
                return fh.read(max_chars)
        except Exception as exc:
            return f"Error reading file: {exc}"

    elif ext == ".pdf":
        try:
            import pdfplumber
            parts: List[str] = []
            total = 0
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages[:8]:
                    txt = page.extract_text() or ""
                    if txt:
                        parts.append(txt)
                        total += len(txt)
                        if total >= max_chars:
                            break
            return "\n\n".join(parts)[:max_chars]
        except Exception:
            try:
                try:
                    from pypdf import PdfReader  # type: ignore
                except ImportError:
                    from PyPDF2 import PdfReader  # type: ignore
                with open(file_path, "rb") as f:
                    r = PdfReader(f)
                    parts = []
                    total = 0
                    for p in r.pages[:8]:
                        txt = p.extract_text() or ""
                        parts.append(txt)
                        total += len(txt)
                        if total >= max_chars:
                            break
                    return "\n\n".join(parts)[:max_chars]
            except Exception as exc:
                return f"Error extracting PDF: {exc}"

    elif ext == ".docx":
        try:
            import docx
            doc = docx.Document(file_path)
            return "\n".join([p.text for p in doc.paragraphs if p.text])[:max_chars]
        except Exception as exc:
            return f"Error reading DOCX: {exc}"

    return f"Document format {ext} cannot be read as plain text."


def _restore_from_trash(original: Path) -> bool:
    if _SYS != "Windows":
        return False
    try:
        import win32com.client
        shell = win32com.client.Dispatch("Shell.Application")
        bin_folder = shell.NameSpace(10)
        for item in bin_folder.Items():
            if (
                str(bin_folder.GetDetailsOf(item, 1)).strip().lower() == str(original.parent).strip().lower()
                and str(item.Name).strip().lower() == original.name.strip().lower()
            ):
                item.InvokeVerb("UNDELETE")
                return True
    except Exception:
        pass
    return False


# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================


def file_commander(action: str, query: str = "", path: str = "", content: str = "") -> ToolExecutionResult:
    act = str(action or "").lower().strip()
    query = str(query or "").strip()
    path = str(path or "").strip()
    user = get_user_name()

    if act in ("locate", "search", "find"):
        if not query:
            return ToolExecutionResult(status="failed", message="Please provide a search query.")
        target_root = Path(path).expanduser().resolve() if path else None
        results = _search_files_fast(query, root_dir=target_root)
        if not results:
            return ToolExecutionResult(
                status="unverified",
                message=f"I searched your folders, {user}, but found no files matching '{query}'."
            )
        lines = [f"- {p.name} ({p.parent})" for p in results]
        return ToolExecutionResult(
            status="done",
            message=f"Located {len(results)} file(s) matching '{query}', {user}:\n\n" + "\n".join(lines),
            data={"matches": [str(p) for p in results]},
        )

    elif act == "open":
        target = Path(path).expanduser().resolve() if path else None
        if not target or not target.exists():
            if path and not query:
                return ToolExecutionResult(status="failed", message=f"File not found: '{path}'.")
            matches = _search_files_fast(query or path, max_results=1)
            if matches:
                target = matches[0]
            else:
                return ToolExecutionResult(status="failed", message=f"Could not locate file to open: '{query or path}'.")

        try:
            if _SYS == "Windows":
                os.startfile(str(target))
            elif _SYS == "Darwin":
                subprocess.Popen(["open", str(target)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                subprocess.Popen(["xdg-open", str(target)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return ToolExecutionResult(
                status="done",
                message=f"Opened '{target.name}' in its default application, {user}.",
                data={"path": str(target)},
            )
        except Exception as exc:
            return ToolExecutionResult(status="failed", message=f"Failed to open '{target.name}': {exc}")

    elif act in ("reveal", "show_in_explorer"):
        target = Path(path).expanduser().resolve() if path else None
        if not target or not target.exists():
            if path and not query:
                return ToolExecutionResult(status="failed", message=f"File not found: '{path}'.")
            matches = _search_files_fast(query or path, max_results=1)
            if matches:
                target = matches[0]
            else:
                return ToolExecutionResult(status="failed", message=f"Could not find '{query or path}' to reveal.")

        try:
            if _SYS == "Windows":
                subprocess.Popen(["explorer", f"/select,{target}"])
                return ToolExecutionResult(status="done", message=f"Revealed '{target.name}' in File Explorer, {user}.")
            if _SYS == "Darwin":
                subprocess.Popen(["open", "-R", str(target)])
                return ToolExecutionResult(status="done", message=f"Revealed '{target.name}' in Finder, {user}.")
            subprocess.Popen(["xdg-open", str(target.parent)])
            return ToolExecutionResult(status="done", message=f"Opened folder containing '{target.name}', {user}.")
        except Exception as exc:
            return ToolExecutionResult(status="failed", message=f"Error revealing file: {exc}")

    elif act == "read":
        target = Path(path).expanduser().resolve() if path else None
        if not target or not target.exists():
            if path and not query:
                return ToolExecutionResult(status="failed", message=f"File not found: '{path}'.")
            matches = _search_files_fast(query or path, max_results=1)
            if matches:
                target = matches[0]
            else:
                return ToolExecutionResult(status="failed", message=f"File not found: '{query or path}'.")

        text = _read_document_content(target)
        return ToolExecutionResult(
            status="done",
            message=f"Contents of '{target.name}':\n\n{text[:2000]}",
            data={"content": text, "path": str(target)},
        )

    elif act in ("write", "create"):
        if not path:
            return ToolExecutionResult(status="failed", message=f"Please specify target file path, {user}.")
        target = Path(path).expanduser().resolve()
        if _is_protected_delete_target(target):
            return ToolExecutionResult(status="failed", message=f"Refused to write to protected path: '{target}'.")
        existed = target.exists()
        previous: Optional[str] = None
        undoable = True
        if existed:
            try:
                if target.stat().st_size <= 1_000_000:
                    previous = target.read_text(encoding="utf-8", errors="replace")
                else:
                    undoable = False
            except Exception:
                undoable = False

        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(str(content or ""), encoding="utf-8")
        if undoable:
            if not existed:
                GLOBAL_UNDO.push("file_write", f"created {target.name}", lambda p=target: (p.unlink(missing_ok=True) or True))
            elif previous is not None:
                def _restore_prev(p=target, prev=previous):
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_text(prev, encoding="utf-8")
                    return True
                GLOBAL_UNDO.push("file_write", f"overwrote {target.name}", _restore_prev)
        return ToolExecutionResult(status="done", message=f"File saved: '{target.name}', {user}.", data={"path": str(target)})

    elif act in ("delete", "remove", "trash"):
        # Never fuzzy-search when an explicit path was supplied for deletion.
        if path:
            target = Path(path).expanduser().resolve()
            if not target.exists():
                return ToolExecutionResult(status="failed", message=f"File not found: '{path}'. Nothing was deleted.")
        else:
            if not query:
                return ToolExecutionResult(status="failed", message="Specify the exact file path to delete.")
            matches = _search_files_fast(query, max_results=1)
            if not matches:
                return ToolExecutionResult(status="failed", message=f"File not found: '{query}'.")
            target = matches[0].resolve()

        if _is_protected_delete_target(target):
            return ToolExecutionResult(status="failed", message=f"Refused to delete protected path: '{target}'.")

        if GLOBAL_SAFETY_GATE.is_confirmation_enabled():
            confirmed = GLOBAL_SAFETY_GATE.request_authorization(
                title=f"File Deletion: {target.name}",
                details=f"Delete '{target}'?"
            )
            if not confirmed:
                return ToolExecutionResult(status="failed", message="File deletion cancelled.")

        if HAVE_TRASH:
            send2trash(str(target))
            GLOBAL_UNDO.push("file_trash", f"trashed {target.name}", lambda p=target: _restore_from_trash(p))
            return ToolExecutionResult(status="done", message=f"Moved '{target.name}' to the Recycle Bin, {user}.")
        if target.is_file():
            target.unlink()
        else:
            shutil.rmtree(target)
        return ToolExecutionResult(status="done", message=f"Permanently deleted '{target.name}' (send2trash not installed), {user}.")

    elif act == "list_dir":
        target = Path(path).expanduser().resolve() if path else Path.cwd()
        if not target.is_dir():
            return ToolExecutionResult(status="failed", message=f"Path is not a directory: {path}")
        entries = [p.name + ("/" if p.is_dir() else "") for p in sorted(target.iterdir())][:40]
        return ToolExecutionResult(
            status="done",
            message=f"Directory contents of {target.name}:\n" + ", ".join(entries),
            data={"entries": entries},
        )

    return ToolExecutionResult(status="failed", message=f"Unknown file commander action: '{action}'")


TOOL_DEFINITION = {
    "name": "file_commander",
    "description": "Fast file location across user folders, opening files, revealing in Explorer/Finder, reading docs, writing files, and safe trash.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "Action: 'locate', 'open', 'reveal', 'read', 'write', 'delete', 'list_dir'"},
            "query": {"type": "STRING", "description": "Filename or keyword to locate"},
            "path": {"type": "STRING", "description": "File or folder path"},
            "content": {"type": "STRING", "description": "Content to write when action is 'write'"}
        },
        "required": ["action"]
    },
    "handler": file_commander
}
