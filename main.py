"""
JARVIS - Dynamic Island Edition Entrypoint
Standalone morphing Dynamic Island AI desktop co-pilot.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import atexit
import faulthandler
from pathlib import Path
import signal
import sys
import threading

# When launched silently via pythonw.exe (no console), route output and native fault dumps
# to a small rotating runtime log so hangs or crashes are never invisible.
if sys.stdout is None or sys.stderr is None:
    try:
        _log_dir = Path(__file__).resolve().parent / "config" / "temp"
        _log_dir.mkdir(parents=True, exist_ok=True)
        _log_path = _log_dir / "jarvis_runtime.log"
        _mode = "w" if (_log_path.exists() and _log_path.stat().st_size > 1_048_576) else "a"
        _rt_log = open(_log_path, _mode, encoding="utf-8", errors="replace", buffering=1)
        if sys.stdout is None:
            sys.stdout = _rt_log
        if sys.stderr is None:
            sys.stderr = _rt_log
        try:
            faulthandler.enable(file=_rt_log)
        except Exception:
            pass
        atexit.register(_rt_log.close)
    except Exception:
        pass

# Force UTF-8 console streams for Unicode and emojis.
for _stream_name in ("stdout", "stderr"):
    _stream = getattr(sys, _stream_name, None)
    if _stream is not None and hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication

from config import ensure_dashboard_token, load_config
from core.engine import GLOBAL_ENGINE
from dashboard.server import get_local_ip, start_dashboard_server
from gui.dynamic_island import JarvisDynamicIsland


def print_welcome_banner() -> None:
    banner = r"""
     ██╗ █████╗ ██████╗ ██╗   ██╗██╗███████╗
     ██║██╔══██╗██╔══██╗██║   ██║██║██╔════╝
     ██║███████║██████╔╝██║   ██║██║███████╗
     ██║██╔══██║██╔══██╗╚██╗ ██╔╝██║╚════██║
██╗  ██║██║  ██║██║  ██║ ╚████╔╝ ██║███████║
╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝  ╚═══╝  ╚═╝╚══════╝
    """
    print(banner)
    print("  " + "=" * 65)
    print("  >> WATERMARK: Made by - Soumya shrichandani | Dynamic Island <<")
    print("  " + "=" * 65 + "\n")


def main() -> None:
    print_welcome_banner()
    cfg = load_config()

    # 1. Start authenticated Remote Mobile Dashboard (defaults to 127.0.0.1 for safety)
    dash_cfg = cfg.get("remote_dashboard") or {}
    if dash_cfg.get("enabled", True):
        host = str(dash_cfg.get("host") or "127.0.0.1").strip()
        try:
            port = int(dash_cfg.get("port", 8080))
        except (TypeError, ValueError):
            port = 8080
        _thread, ok, err = start_dashboard_server(host=host, port=port)
        if ok:
            token = ensure_dashboard_token()
            if host in ("127.0.0.1", "localhost", "::1"):
                print(f"[Dashboard] Live locally at http://127.0.0.1:{port}/?token={token}")
            else:
                local_ip = get_local_ip()
                print(f"[Dashboard] Live on LAN at http://{local_ip}:{port}/?token={token}")
        else:
            print(f"[Dashboard] Could not start on {host}:{port}: {err}")

    # 2. Initialize Qt Application (Dynamic Island-only mode)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setQuitOnLastWindowClosed(False)

    # 3. Build & show morphing Dynamic Island at top-center
    island = JarvisDynamicIsland()
    island.show()

    # 4. Graceful shutdown on exit or Ctrl+C
    def _shutdown() -> None:
        try:
            if hasattr(island, "shutdown"):
                island.shutdown()
        except Exception as exc:
            print(f"[Main] Island shutdown notice: {exc}")
        try:
            GLOBAL_ENGINE.stop()
        except Exception as exc:
            print(f"[Main] Engine shutdown notice: {exc}")

    app.aboutToQuit.connect(_shutdown)

    def _sigint_handler(_signum, _frame) -> None:
        app.quit()

    try:
        signal.signal(signal.SIGINT, _sigint_handler)
        # Keep Python signal processing responsive while Qt event loop runs.
        _sig_timer = QTimer()
        _sig_timer.start(250)
        _sig_timer.timeout.connect(lambda: None)
    except Exception:
        pass

    # 5. Start Central Engine on background thread
    threading.Thread(target=GLOBAL_ENGINE.start, name="JarvisEngineInit", daemon=True).start()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
