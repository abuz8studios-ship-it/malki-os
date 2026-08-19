"""Hardware auto-detection — CPU, GPU, RAM, Ollama, vLLM, internet."""
from __future__ import annotations
import psutil
import socket
import httpx
from typing import Dict, Any

try:
    import pynvml
    pynvml.nvmlInit()
    _HAS_NVML = True
except Exception:
    _HAS_NVML = False


async def _check_url(url: str, timeout: float = 1.5) -> bool:
    try:
        async with httpx.AsyncClient(timeout=timeout) as c:
            r = await c.get(url)
            return r.status_code < 500
    except Exception:
        return False


def _gpu_info() -> Dict[str, Any]:
    if not _HAS_NVML:
        return {"detected": False, "devices": []}
    try:
        n = pynvml.nvmlDeviceGetCount()
        devs = []
        for i in range(n):
            h = pynvml.nvmlDeviceGetHandleByIndex(i)
            mem = pynvml.nvmlDeviceGetMemoryInfo(h)
            util = pynvml.nvmlDeviceGetUtilizationRates(h)
            try:
                temp = pynvml.nvmlDeviceGetTemperature(h, pynvml.NVML_TEMPERATURE_GPU)
            except Exception:
                temp = None
            devs.append({
                "index": i,
                "name": pynvml.nvmlDeviceGetName(h).decode() if isinstance(pynvml.nvmlDeviceGetName(h), bytes) else pynvml.nvmlDeviceGetName(h),
                "vram_total_gb": round(mem.total / 1024**3, 1),
                "vram_used_gb": round(mem.used / 1024**3, 1),
                "util_pct": util.gpu,
                "temp_c": temp,
            })
        return {"detected": n > 0, "devices": devs, "count": n}
    except Exception as e:
        return {"detected": False, "error": str(e), "devices": []}


def _internet() -> bool:
    try:
        socket.setdefaulttimeout(1.0)
        socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect(("1.1.1.1", 53))
        return True
    except Exception:
        return False


async def scan() -> Dict[str, Any]:
    from ..config import CONFIG
    cpu = {
        "logical": psutil.cpu_count(logical=True),
        "physical": psutil.cpu_count(logical=False),
        "util_pct": psutil.cpu_percent(interval=0.1),
    }
    vm = psutil.virtual_memory()
    ram = {
        "total_gb": round(vm.total / 1024**3, 1),
        "used_gb": round(vm.used / 1024**3, 1),
        "pct": vm.percent,
    }
    disk = psutil.disk_usage("/")
    disk_info = {
        "total_gb": round(disk.total / 1024**3, 1),
        "free_gb": round(disk.free / 1024**3, 1),
        "pct": disk.percent,
    }
    ollama_url = CONFIG["models"]["ollama"]["host"] + "/api/tags"
    vllm_url = CONFIG["models"]["vllm"]["host"] + "/v1/models"
    return {
        "cpu": cpu,
        "ram": ram,
        "disk": disk_info,
        "gpu": _gpu_info(),
        "ollama_alive": await _check_url(ollama_url),
        "vllm_alive": await _check_url(vllm_url),
        "internet": _internet(),
    }
