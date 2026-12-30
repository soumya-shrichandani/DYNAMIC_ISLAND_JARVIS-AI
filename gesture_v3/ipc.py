"""
JARVIS - Local Loopback IPC Bridge for Gesture Canvas Workstation
Zero-dependency authenticated 127.0.0.1 JSON-line command server & client so JARVIS voice
commands can live-switch Canvas mode, pick colors, clear/save, and draw neon strokes.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import json
import queue
import secrets
import socket
import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional

from core.atomic_io import read_json, write_json

IPC_INFO_FILE = Path(__file__).resolve().parent.parent / "config" / "temp" / "gesture_ipc.json"


class GestureIPCServer:
    """Background 127.0.0.1 JSON-line server feeding commands into SystemController's loop."""

    def __init__(self):
        self.commands: "queue.Queue[Dict[str, Any]]" = queue.Queue()
        self._state: Dict[str, Any] = {"mode": "mouse", "draw_mode": False, "sleep_mode": False}
        self._state_lock = threading.Lock()
        self._token = secrets.token_urlsafe(18)
        self._sock: Optional[socket.socket] = None
        self._thread: Optional[threading.Thread] = None
        self._stop_ev = threading.Event()
        self.port = 0

    def update_state(self, *, draw_mode: bool, sleep_mode: bool) -> None:
        with self._state_lock:
            self._state = {
                "mode": "sleep" if sleep_mode else ("drawing" if draw_mode else "mouse"),
                "draw_mode": bool(draw_mode),
                "sleep_mode": bool(sleep_mode),
            }

    def start(self) -> bool:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("127.0.0.1", 0))
            sock.listen(8)
            sock.settimeout(0.4)
            self._sock = sock
            self.port = int(sock.getsockname()[1])
            write_json(
                IPC_INFO_FILE,
                {"host": "127.0.0.1", "port": self.port, "token": self._token, "started_at": time.time()},
                private=True,
            )
            self._stop_ev.clear()
            self._thread = threading.Thread(target=self._serve, name="GestureIPC", daemon=True)
            self._thread.start()
            return True
        except Exception as exc:
            print(f"[GestureIPC] Server start error: {exc}")
            return False

    def stop(self) -> None:
        self._stop_ev.set()
        if self._sock is not None:
            try:
                self._sock.close()
            except Exception:
                pass
            self._sock = None
        if self._thread is not None:
            self._thread.join(timeout=0.8)
            self._thread = None
        try:
            IPC_INFO_FILE.unlink(missing_ok=True)
        except Exception:
            pass

    def _serve(self) -> None:
        while not self._stop_ev.is_set() and self._sock is not None:
            try:
                conn, _addr = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            try:
                with conn:
                    conn.settimeout(2.0)
                    buf = bytearray()
                    while len(buf) < 512 * 1024:
                        chunk = conn.recv(8192)
                        if not chunk:
                            break
                        buf.extend(chunk)
                        if b"\n" in chunk:
                            break
                    line = buf.split(b"\n", 1)[0].decode("utf-8", errors="replace").strip()
                    req = json.loads(line) if line else {}
                    if not isinstance(req, dict) or not secrets.compare_digest(str(req.get("token") or ""), self._token):
                        conn.sendall(b'{"ok":false,"error":"unauthorized"}\n')
                        continue
                    cmd = str(req.get("cmd") or "").strip().lower()
                    if cmd == "ping":
                        with self._state_lock:
                            resp = {"ok": True, **self._state}
                    else:
                        self.commands.put(req)
                        resp = {"ok": True, "queued": cmd}
                    conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
            except Exception as exc:
                try:
                    conn.sendall((json.dumps({"ok": False, "error": str(exc)}) + "\n").encode("utf-8"))
                except Exception:
                    pass


def send_gesture_command(cmd: str, payload: Optional[Dict[str, Any]] = None, timeout: float = 2.5) -> Dict[str, Any]:
    """Sends one authenticated command to a running gesture_runner.py process."""
    info = read_json(IPC_INFO_FILE, default=None)
    if not isinstance(info, dict):
        return {"ok": False, "error": "gesture_ipc_not_running"}
    port = int(info.get("port") or 0)
    token = str(info.get("token") or "")
    if not port or not token:
        return {"ok": False, "error": "invalid_ipc_info"}

    msg: Dict[str, Any] = {"cmd": cmd, "token": token}
    if payload:
        msg.update(payload)
    raw = (json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8")
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout) as sock:
            sock.settimeout(timeout)
            sock.sendall(raw)
            buf = bytearray()
            while len(buf) < 65536:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                buf.extend(chunk)
                if b"\n" in chunk:
                    break
            return json.loads(buf.split(b"\n", 1)[0].decode("utf-8", errors="replace"))
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def wait_for_gesture_ipc(timeout_s: float = 6.0) -> bool:
    deadline = time.monotonic() + max(0.5, timeout_s)
    while time.monotonic() < deadline:
        res = send_gesture_command("ping", timeout=0.6)
        if res.get("ok"):
            return True
        time.sleep(0.25)
    return False
