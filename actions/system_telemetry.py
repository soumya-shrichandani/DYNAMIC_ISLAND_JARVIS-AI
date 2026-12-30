"""
JARVIS - System Hardware Telemetry
Real-time diagnostics for CPU, GPU, RAM, Disk storage, and battery health.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import atexit
import os
import platform
import threading
import time
from typing import Any, Dict, Optional

import psutil

from core.action_registry import ToolExecutionResult

_nvml_lock = threading.Lock()
_nvml_mod = None
_nvml_ready: Optional[bool] = None


def _shutdown_nvml() -> None:
    global _nvml_mod
    if _nvml_mod is not None:
        try:
            _nvml_mod.nvmlShutdown()
        except Exception:
            pass
        _nvml_mod = None


atexit.register(_shutdown_nvml)


def _get_gpu_info() -> Dict[str, Any]:
    global _nvml_mod, _nvml_ready
    with _nvml_lock:
        if _nvml_ready is False:
            return {"name": None, "load": None, "mem_percent": None, "temp_c": None}
        try:
            if _nvml_mod is None:
                import pynvml  # type: ignore
                pynvml.nvmlInit()
                _nvml_mod = pynvml
                _nvml_ready = True
            handle = _nvml_mod.nvmlDeviceGetHandleByIndex(0)
            gpu_name = _nvml_mod.nvmlDeviceGetName(handle)
            if isinstance(gpu_name, bytes):
                gpu_name = gpu_name.decode("utf-8", errors="replace")
            util = _nvml_mod.nvmlDeviceGetUtilizationRates(handle)
            gpu_mem = _nvml_mod.nvmlDeviceGetMemoryInfo(handle)
            temp = _nvml_mod.nvmlDeviceGetTemperature(handle, _nvml_mod.NVML_TEMPERATURE_GPU)
            return {
                "name": gpu_name,
                "load": util.gpu,
                "mem_percent": round((gpu_mem.used / gpu_mem.total) * 100, 1) if gpu_mem.total else None,
                "temp_c": temp,
            }
        except Exception:
            _nvml_ready = False
            return {"name": None, "load": None, "mem_percent": None, "temp_c": None}


def get_telemetry_snapshot() -> Dict[str, Any]:
    """Captures complete instant hardware readout with real sampling window."""
    cpu_cores = psutil.cpu_percent(interval=0.15, percpu=True)
    cpu_percent = round(sum(cpu_cores) / len(cpu_cores), 1) if cpu_cores else psutil.cpu_percent(interval=0.1)
    cpu_count = psutil.cpu_count(logical=True)

    mem = psutil.virtual_memory()
    ram_total_gb = round(mem.total / (1024**3), 1)
    ram_used_gb = round(mem.used / (1024**3), 1)
    ram_percent = mem.percent

    if platform.system() == "Windows":
        sys_drive = (os.environ.get("SystemDrive") or "C:").rstrip("\\/") + "\\"
    else:
        sys_drive = "/"
    disk = psutil.disk_usage(sys_drive)
    disk_total_gb = round(disk.total / (1024**3), 1)
    disk_free_gb = round(disk.free / (1024**3), 1)
    disk_percent = disk.percent

    battery = psutil.sensors_battery()
    battery_info = (
        {"percent": battery.percent, "plugged": battery.power_plugged}
        if battery is not None else
        {"percent": None, "plugged": None}
    )

    gpu_info = _get_gpu_info()

    return {
        "cpu_percent": cpu_percent,
        "cpu_cores": cpu_cores,
        "cpu_count": cpu_count,
        "ram_total_gb": ram_total_gb,
        "ram_used_gb": ram_used_gb,
        "ram_percent": ram_percent,
        "disk_total_gb": disk_total_gb,
        "disk_free_gb": disk_free_gb,
        "disk_percent": disk_percent,
        "gpu": gpu_info,
        "battery": battery_info,
        "timestamp": time.time(),
    }


# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================


def system_telemetry(detailed: bool = False) -> ToolExecutionResult:
    """Provides human-readable diagnostic status of system health and hardware utilization."""
    snap = get_telemetry_snapshot()
    cpu_p = snap["cpu_percent"]
    ram_p = snap["ram_percent"]
    ram_u = snap["ram_used_gb"]
    ram_t = snap["ram_total_gb"]
    disk_p = snap["disk_percent"]
    disk_f = snap["disk_free_gb"]
    gpu = snap["gpu"]
    batt = snap["battery"]

    summary = (
        f"Diagnostic Report: CPU load is at {cpu_p}%, RAM utilization is at {ram_p}% "
        f"({ram_u} GB of {ram_t} GB used). Main storage has {disk_f} GB free ({disk_p}% allocated)."
    )
    if gpu.get("name"):
        summary += f" GPU ({gpu['name']}) load is at {gpu['load']}% at {gpu['temp_c']}°C."
    if batt.get("percent") is not None:
        plug = "plugged in" if batt.get("plugged") else "on battery"
        summary += f" Battery is at {batt['percent']:.0f}% ({plug})."
    if detailed and snap.get("cpu_cores"):
        core_str = ", ".join(f"C{i}:{v:.0f}%" for i, v in enumerate(snap["cpu_cores"]))
        summary += f" Per-core load: {core_str}."

    return ToolExecutionResult(status="done", message=summary, data=snap)


TOOL_DEFINITION = {
    "name": "system_telemetry",
    "description": "Reads hardware telemetry including CPU utilization, RAM usage, GPU status, disk capacity, and battery health.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "detailed": {
                "type": "BOOLEAN",
                "description": "Whether to return detailed core-by-core telemetry data."
            }
        }
    },
    "handler": system_telemetry
}
