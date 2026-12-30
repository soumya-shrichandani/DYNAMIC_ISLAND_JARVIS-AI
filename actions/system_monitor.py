# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
"""
System Monitor — background metric checks with voice alert support.
Zero subprocess calls on all platforms — uses ctypes/pynvml/psutil/wmi only.
"""

from __future__ import annotations

import atexit
import ctypes
import os
import platform
import threading
import time

import psutil

_OS = platform.system()  # "Windows" | "Darwin" | "Linux"

DEFAULT_THRESHOLDS = {
    "cpu":     90.0,
    "ram":     90.0,
    "temp":    85.0,
    "gpu":     95.0,
    "battery": 20.0,
}

_COOLDOWN   = 300
_CPU_STREAK = 3

# ── NVML lazy single-init with clean shutdown ────────────────────────────────
_nvml_lock = threading.Lock()
_nvml_lib = None
_nvml_ok: bool | None = None
_pynvml_mod = None
_pynvml_ok: bool | None = None


def _shutdown_nvml() -> None:
    global _nvml_lib, _pynvml_mod
    if _pynvml_mod is not None:
        try:
            _pynvml_mod.nvmlShutdown()
        except Exception:
            pass
        _pynvml_mod = None
    if _nvml_lib is not None:
        try:
            _nvml_lib.nvmlShutdown()
        except Exception:
            pass
        _nvml_lib = None


atexit.register(_shutdown_nvml)


def _nvml_gpu() -> float:
    """GPU utilisation via NVML ctypes — zero subprocess on all platforms."""
    global _nvml_lib, _nvml_ok
    with _nvml_lock:
        if _nvml_ok is False:
            return -1.0
        try:
            class _Util(ctypes.Structure):
                _fields_ = [("gpu", ctypes.c_uint), ("memory", ctypes.c_uint)]

            if _nvml_lib is None:
                if _OS == "Windows":
                    sys_root = os.environ.get("SystemRoot", r"C:\Windows")
                    candidates = ("nvml", os.path.join(sys_root, "System32", "nvml.dll"))
                    _load = ctypes.WinDLL
                else:
                    candidates = (
                        "libnvidia-ml.so.1",
                        "libnvidia-ml.so",
                        "libnvidia-ml.dylib",
                    )
                    _load = ctypes.CDLL
                for name in candidates:
                    try:
                        lib = _load(name)
                        lib.nvmlInit_v2.argtypes = []
                        lib.nvmlInit_v2.restype = ctypes.c_int
                        lib.nvmlShutdown.argtypes = []
                        lib.nvmlShutdown.restype = ctypes.c_int
                        lib.nvmlDeviceGetHandleByIndex_v2.argtypes = [ctypes.c_uint, ctypes.POINTER(ctypes.c_void_p)]
                        lib.nvmlDeviceGetHandleByIndex_v2.restype = ctypes.c_int
                        lib.nvmlDeviceGetUtilizationRates.argtypes = [ctypes.c_void_p, ctypes.POINTER(_Util)]
                        lib.nvmlDeviceGetUtilizationRates.restype = ctypes.c_int
                        if lib.nvmlInit_v2() == 0:
                            _nvml_lib = lib
                            break
                    except Exception:
                        continue

            if _nvml_lib is None:
                _nvml_ok = False
                return -1.0

            dev = ctypes.c_void_p()
            if _nvml_lib.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(dev)) != 0:
                return -1.0
            u = _Util()
            if _nvml_lib.nvmlDeviceGetUtilizationRates(dev, ctypes.byref(u)) != 0:
                return -1.0
            _nvml_ok = True
            return float(u.gpu)
        except Exception:
            _nvml_ok = False
            return -1.0


def _get_gpu_usage() -> float:
    global _pynvml_mod, _pynvml_ok
    with _nvml_lock:
        if _pynvml_ok is not False:
            try:
                if _pynvml_mod is None:
                    import pynvml  # type: ignore
                    pynvml.nvmlInit()
                    _pynvml_mod = pynvml
                    _pynvml_ok = True
                h = _pynvml_mod.nvmlDeviceGetHandleByIndex(0)
                return float(_pynvml_mod.nvmlDeviceGetUtilizationRates(h).gpu)
            except Exception:
                _pynvml_ok = False
    return _nvml_gpu()


def _get_cpu_temp() -> float:
    try:
        temps = psutil.sensors_temperatures()
        for name in ("coretemp", "k10temp", "cpu_thermal", "acpitz", "cpu-thermal", "zenpower", "it8688"):
            if name in temps and temps[name]:
                return float(temps[name][0].current)
        for entries in temps.values():
            if entries:
                return float(entries[0].current)
    except Exception:
        pass

    if _OS == "Windows":
        inited = False
        try:
            import pythoncom  # type: ignore
            pythoncom.CoInitialize()
            inited = True
        except Exception:
            pass
        try:
            import wmi  # type: ignore
            w = wmi.WMI(namespace="root/wmi")
            tz = w.MSAcpi_ThermalZoneTemperature()
            if tz:
                return (tz[0].CurrentTemperature / 10.0) - 273.15
        except Exception:
            pass
        finally:
            if inited:
                try:
                    import pythoncom  # type: ignore
                    pythoncom.CoUninitialize()
                except Exception:
                    pass

    return -1.0


def get_system_status() -> dict:
    """Snapshot of current system metrics for status checks."""
    cpu  = psutil.cpu_percent(interval=0.2)
    ram  = psutil.virtual_memory()
    temp = _get_cpu_temp()
    gpu  = _get_gpu_usage()

    boot_time   = psutil.boot_time()
    uptime_secs = max(0.0, time.time() - boot_time)
    uptime_h    = int(uptime_secs // 3600)
    uptime_m    = int((uptime_secs % 3600) // 60)

    return {
        "cpu_percent":   round(cpu, 1),
        "ram_percent":   round(ram.percent, 1),
        "ram_used_gb":   round(ram.used / 1024 ** 3, 1),
        "ram_total_gb":  round(ram.total / 1024 ** 3, 1),
        "cpu_temp_c":    round(temp, 1) if temp > 0 else None,
        "gpu_percent":   round(gpu, 1) if gpu >= 0 else None,
        "uptime":        f"{uptime_h}h {uptime_m}m",
        "process_count": len(psutil.pids()),
    }


class SystemMonitor:
    """Thread-safe stateful monitor — cooldown state persists across session reconnections."""

    def __init__(self, thresholds: dict | None = None):
        self.thresholds   = {**DEFAULT_THRESHOLDS, **(thresholds or {})}
        self._lock        = threading.Lock()
        self._last_alert: dict[str, float] = {}
        self._cpu_streak  = 0

    def _can_alert_unlocked(self, key: str) -> bool:
        return (time.monotonic() - self._last_alert.get(key, 0.0)) > _COOLDOWN

    def _record_unlocked(self, key: str) -> None:
        self._last_alert[key] = time.monotonic()

    def check(self) -> str | None:
        try:
            cpu  = psutil.cpu_percent(interval=0.1)
            ram  = psutil.virtual_memory().percent
            temp = _get_cpu_temp()
            gpu  = _get_gpu_usage()
        except Exception:
            return None

        alerts: list[str] = []
        with self._lock:
            if cpu >= self.thresholds["cpu"]:
                self._cpu_streak += 1
                if self._cpu_streak >= _CPU_STREAK and self._can_alert_unlocked("cpu"):
                    alerts.append(
                        f"[SYSTEM_ALERT] CPU usage has been critically high ({cpu:.0f}%) "
                        "for several seconds. Warn the user in their language and suggest "
                        "closing heavy applications."
                    )
                    self._record_unlocked("cpu")
                    self._cpu_streak = 0
            else:
                self._cpu_streak = 0

            if ram >= self.thresholds["ram"] and self._can_alert_unlocked("ram"):
                alerts.append(
                    f"[SYSTEM_ALERT] RAM is at {ram:.0f}% — nearly exhausted. "
                    "Warn the user in their language and suggest freeing memory."
                )
                self._record_unlocked("ram")

            if temp > 0 and temp >= self.thresholds["temp"] and self._can_alert_unlocked("temp"):
                alerts.append(
                    f"[SYSTEM_ALERT] CPU temperature is {temp:.0f}°C — above the safe limit. "
                    "Warn the user in their language and advise reducing system load "
                    "or checking cooling."
                )
                self._record_unlocked("temp")

            if gpu >= 0 and gpu >= self.thresholds["gpu"] and self._can_alert_unlocked("gpu"):
                alerts.append(
                    f"[SYSTEM_ALERT] GPU load is at {gpu:.0f}%. "
                    "Briefly inform the user in their language."
                )
                self._record_unlocked("gpu")

        return " ".join(alerts) if alerts else None

    def check_structured(self) -> list[dict]:
        """Returns structured health alerts (CPU, RAM, Temp, GPU, Low Battery) for HUD/Toast UI."""
        alerts: list[dict] = []
        try:
            cpu  = psutil.cpu_percent(interval=0.1)
            ram  = psutil.virtual_memory().percent
            temp = _get_cpu_temp()
            gpu  = _get_gpu_usage()
            batt = psutil.sensors_battery()
        except Exception:
            return alerts

        with self._lock:
            if cpu >= self.thresholds["cpu"]:
                self._cpu_streak += 1
                if self._cpu_streak >= _CPU_STREAK and self._can_alert_unlocked("cpu"):
                    alerts.append({
                        "key": "cpu",
                        "title": "High CPU Load",
                        "message": f"CPU usage spiked to {cpu:.0f}%. Heavy background tasks may slow down your PC.",
                        "severity": "warning",
                    })
                    self._record_unlocked("cpu")
                    self._cpu_streak = 0
            else:
                self._cpu_streak = 0

            if ram >= self.thresholds["ram"] and self._can_alert_unlocked("ram"):
                alerts.append({
                    "key": "ram",
                    "title": "High Memory Usage",
                    "message": f"RAM utilization reached {ram:.0f}%. Consider closing unused browser tabs or apps.",
                    "severity": "warning",
                })
                self._record_unlocked("ram")

            if temp > 0 and temp >= self.thresholds["temp"] and self._can_alert_unlocked("temp"):
                alerts.append({
                    "key": "temp",
                    "title": "CPU Thermal Warning",
                    "message": f"CPU temperature is at {temp:.0f}°C. Check airflow or ease system load.",
                    "severity": "critical",
                })
                self._record_unlocked("temp")

            if gpu >= 0 and gpu >= self.thresholds["gpu"] and self._can_alert_unlocked("gpu"):
                alerts.append({
                    "key": "gpu",
                    "title": "High GPU Load",
                    "message": f"GPU utilization is running hot at {gpu:.0f}%.",
                    "severity": "warning",
                })
                self._record_unlocked("gpu")

            if batt is not None and not batt.power_plugged and batt.percent <= self.thresholds["battery"]:
                if self._can_alert_unlocked("battery"):
                    sev = "critical" if batt.percent <= 10 else "warning"
                    alerts.append({
                        "key": "battery",
                        "title": "Low Battery",
                        "message": f"Battery is at {batt.percent:.0f}% on unplugged power. Plug in your charger soon.",
                        "severity": sev,
                    })
                    self._record_unlocked("battery")

        return alerts
