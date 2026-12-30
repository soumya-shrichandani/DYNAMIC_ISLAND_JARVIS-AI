"""
JARVIS - Remote Web & Mobile Cyber Dashboard
Authenticated FastAPI + WebSocket server for remote command and live telemetry streaming.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import asyncio
import hmac
import json
import socket
import threading
from pathlib import Path
from typing import Any, Dict, Optional, Set
from urllib.parse import urlparse

from fastapi import Depends, FastAPI, Header, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from actions.system_telemetry import get_telemetry_snapshot
from config import ensure_dashboard_token, load_config
from core.engine import GLOBAL_ENGINE

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(title="JARVIS Mobile Command Bridge")


def get_local_ip() -> str:
    """Detects LAN IP for mobile connections without leaking sockets."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def _allowed_origins() -> list[str]:
    cfg = load_config().get("remote_dashboard") or {}
    custom = cfg.get("allowed_origins") or []
    origins = [str(o).rstrip("/") for o in custom if isinstance(o, str) and o.strip()]
    port = int(cfg.get("port", 8080) or 8080)
    origins.extend([
        f"http://127.0.0.1:{port}",
        f"http://localhost:{port}",
        f"http://{get_local_ip()}:{port}",
    ])
    return list(dict.fromkeys(origins))


app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type", "X-Jarvis-Token"],
)


class CommandPayload(BaseModel):
    command: str = Field(..., min_length=1, max_length=2000)


class ConnectionManager:
    """Thread-safe real-time WebSocket client subscription manager."""

    def __init__(self):
        self.active_connections: Set[WebSocket] = set()
        self.loop: Optional[asyncio.AbstractEventLoop] = None

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.loop = asyncio.get_running_loop()
        self.active_connections.add(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.discard(websocket)

    async def broadcast(self, message: Dict[str, Any]):
        data_text = json.dumps(message, ensure_ascii=False)
        dead = []
        for connection in list(self.active_connections):
            try:
                await connection.send_text(data_text)
            except Exception:
                dead.append(connection)
        for d in dead:
            self.active_connections.discard(d)

    def broadcast_threadsafe(self, message: Dict[str, Any]) -> None:
        loop = self.loop
        if loop is None or loop.is_closed() or not self.active_connections:
            return
        try:
            asyncio.run_coroutine_threadsafe(self.broadcast(message), loop)
        except Exception:
            pass


MANAGER = ConnectionManager()
_HOOKS_ATTACHED = False
_HOOKS_LOCK = threading.Lock()


def _verify_token(candidate: str) -> bool:
    expected = ensure_dashboard_token()
    if not candidate or not expected:
        return False
    return hmac.compare_digest(str(candidate).strip(), expected)


def _extract_token(
    authorization: Optional[str] = Header(default=None),
    x_jarvis_token: Optional[str] = Header(default=None),
    token: Optional[str] = Query(default=None),
) -> str:
    if x_jarvis_token:
        return x_jarvis_token.strip()
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    if token:
        return token.strip()
    return ""


def require_auth(
    authorization: Optional[str] = Header(default=None),
    x_jarvis_token: Optional[str] = Header(default=None),
    token: Optional[str] = Query(default=None),
) -> None:
    provided = _extract_token(authorization, x_jarvis_token, token)
    if not _verify_token(provided):
        raise HTTPException(status_code=401, detail="Invalid or missing dashboard auth token")


def _origin_allowed(origin: Optional[str]) -> bool:
    if not origin:
        return True  # Non-browser native/CLI clients still pass token auth.
    norm = origin.rstrip("/").lower()
    if norm in {o.lower() for o in _allowed_origins()}:
        return True
    try:
        host = (urlparse(norm).hostname or "").lower()
        return host in ("127.0.0.1", "localhost", "::1")
    except Exception:
        return False


def _attach_engine_hooks() -> None:
    global _HOOKS_ATTACHED
    with _HOOKS_LOCK:
        if _HOOKS_ATTACHED:
            return
        _HOOKS_ATTACHED = True

        def _on_msg(role: str, content: str) -> None:
            MANAGER.broadcast_threadsafe({
                "type": "speech" if role == "assistant" else "user",
                "message": content,
            })

        def _on_log(level: str, line: str) -> None:
            MANAGER.broadcast_threadsafe({"type": "log", "level": level, "message": line})

        def _on_status(status: str) -> None:
            MANAGER.broadcast_threadsafe({"type": "status", "message": status})

        GLOBAL_ENGINE.add_message_callback(_on_msg)
        GLOBAL_ENGINE.add_log_callback(_on_log)
        GLOBAL_ENGINE.add_status_callback(_on_status)


@app.get("/api/telemetry", dependencies=[Depends(require_auth)])
def get_telemetry():
    """Returns live hardware metrics (runs sync in threadpool so event loop stays responsive)."""
    return get_telemetry_snapshot()


@app.post("/api/command", dependencies=[Depends(require_auth)])
def post_command(payload: CommandPayload):
    """Receives authenticated mobile command and dispatches to Jarvis core engine."""
    cmd = payload.command.strip()
    if not cmd:
        raise HTTPException(status_code=400, detail="Command string is empty")
    GLOBAL_ENGINE.process_command(cmd, source="mobile_dashboard")
    return {"status": "dispatched", "command": cmd}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """Authenticated bi-directional telemetry and speech streaming channel."""
    origin = websocket.headers.get("origin")
    if not _origin_allowed(origin):
        await websocket.close(code=1008, reason="Origin not allowed")
        return

    token = (
        websocket.headers.get("x-jarvis-token")
        or websocket.query_params.get("token")
        or ""
    )
    auth_hdr = websocket.headers.get("authorization") or ""
    if not token and auth_hdr.lower().startswith("bearer "):
        token = auth_hdr[7:].strip()

    if not _verify_token(token):
        await websocket.close(code=1008, reason="Unauthorized")
        return

    await MANAGER.connect(websocket)
    try:
        await websocket.send_text(json.dumps({
            "type": "system",
            "message": "Connected to JARVIS Mobile Bridge"
        }))
        while True:
            raw = await websocket.receive_text()
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                await websocket.send_text(json.dumps({"type": "error", "message": "Invalid JSON frame"}))
                continue
            if not isinstance(parsed, dict):
                await websocket.send_text(json.dumps({"type": "error", "message": "Payload must be a JSON object"}))
                continue
            if parsed.get("type") == "command":
                text = parsed.get("text")
                if isinstance(text, str) and text.strip():
                    GLOBAL_ENGINE.process_command(text.strip()[:2000], source="mobile_ws")
                else:
                    await websocket.send_text(json.dumps({"type": "error", "message": "Command text must be non-empty string"}))
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        print(f"[Dashboard WS] Connection error: {exc}")
    finally:
        MANAGER.disconnect(websocket)


if STATIC_DIR.exists():
    app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")


def start_dashboard_server(
    host: Optional[str] = None,
    port: Optional[int] = None,
    wait_ready_s: float = 2.0,
) -> tuple[Optional[threading.Thread], bool, str]:
    """
    Launches FastAPI uvicorn daemon in a background thread and verifies socket bind.
    Returns (thread, ok, error_message).
    """
    import uvicorn

    cfg = load_config().get("remote_dashboard") or {}
    bind_host = str(host or cfg.get("host") or "127.0.0.1").strip()
    try:
        bind_port = int(port if port is not None else cfg.get("port", 8080))
        if not (1 <= bind_port <= 65535):
            raise ValueError(f"Port out of range: {bind_port}")
    except Exception as exc:
        return None, False, f"Invalid dashboard port: {exc}"

    ensure_dashboard_token()
    _attach_engine_hooks()

    ready = threading.Event()
    state: Dict[str, Any] = {"ok": False, "err": ""}

    def _run():
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind((bind_host, bind_port))
            sock.listen(64)
        except Exception as exc:
            state["err"] = str(exc)
            ready.set()
            return
        try:
            config = uvicorn.Config(app, host=bind_host, port=bind_port, log_level="warning")
            server = uvicorn.Server(config)
            MANAGER.server = server  # type: ignore[attr-defined]
            state["ok"] = True
            ready.set()
            server.run(sockets=[sock])
        except Exception as exc:
            state["ok"] = False
            state["err"] = str(exc)
            ready.set()
        finally:
            try:
                sock.close()
            except Exception:
                pass

    thread = threading.Thread(target=_run, name="JarvisDashboard", daemon=True)
    thread.start()
    ready.wait(timeout=wait_ready_s)
    return thread, bool(state["ok"]), str(state["err"])
