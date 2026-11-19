"""Monitoramento resumido, somente leitura, para a LAN autenticada.

Não expõe caminhos, argumentos de execução, PIDs ou informações pessoais.
GPU e temperaturas são opcionais; indisponibilidade não derruba o painel.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import threading
import time
from pathlib import Path

import psutil

from lhm_sensors import read_cpu_temperature

_NETWORK_LOCK = threading.Lock()
_NETWORK_LAST: tuple[float, int, int] | None = None


def _network_rates() -> dict:
    global _NETWORK_LAST
    counters = psutil.net_io_counters()
    now = time.monotonic()
    up = int(counters.bytes_sent) if counters else 0
    down = int(counters.bytes_recv) if counters else 0
    with _NETWORK_LOCK:
        last = _NETWORK_LAST
        _NETWORK_LAST = (now, up, down)
    if last is None or now <= last[0]:
        return {"upload_kbps": None, "download_kbps": None}
    elapsed = now - last[0]
    return {
        "upload_kbps": round(max(0, up - last[1]) / elapsed / 1024, 1),
        "download_kbps": round(max(0, down - last[2]) / elapsed / 1024, 1),
    }


def _top_processes() -> dict:
    processes = []
    for process in psutil.process_iter(attrs=["name", "memory_info"]):
        try:
            name = (process.info.get("name") or "").strip()
            if not name:
                continue
            memory = process.info.get("memory_info")
            cpu = max(0.0, float(process.cpu_percent(interval=None)))
            processes.append({
                "name": name[:80],
                "cpu_percent": round(cpu, 1),
                "memory_mb": round(memory.rss / (1024 * 1024), 1) if memory else 0,
            })
        except (psutil.AccessDenied, psutil.NoSuchProcess, psutil.ZombieProcess, OSError):
            continue
    by_cpu = sorted(processes, key=lambda item: item["cpu_percent"], reverse=True)[:5]
    by_ram = sorted(processes, key=lambda item: item["memory_mb"], reverse=True)[:5]
    return {"top_cpu": by_cpu, "top_memory": by_ram}


def _gpu_snapshot() -> dict | None:
    binary = shutil.which("nvidia-smi")
    if not binary and os.name == "nt":
        program_files = os.environ.get("ProgramFiles")
        if program_files:
            candidate = Path(program_files) / "NVIDIA Corporation/NVSMI/nvidia-smi.exe"
            if candidate.is_file():
                binary = str(candidate)
    if not binary:
        return None
    try:
        result = subprocess.run(
            [binary, "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=2.5, shell=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            check=False,
        )
        if result.returncode:
            return None
        line = next((line for line in result.stdout.splitlines() if line.strip()), "")
        parts = [part.strip() for part in line.split(",")]
        if len(parts) != 5:
            return None
        name, usage, mem_used, mem_total, temp = parts
        def numeric(value):
            try:
                return float(value)
            except ValueError:
                return None
        return {
            "name": name[:80],
            "utilization_percent": numeric(usage),
            "memory_used_mb": numeric(mem_used),
            "memory_total_mb": numeric(mem_total),
            "temperature_c": numeric(temp),
        }
    except (OSError, StopIteration, ValueError, subprocess.TimeoutExpired):
        return None


def _system_temperature() -> float | None:
    try:
        sensors = psutil.sensors_temperatures()
        for readings in sensors.values():
            for sensor in readings:
                if sensor.current is not None and -20 <= sensor.current <= 125:
                    return round(float(sensor.current), 1)
    except (AttributeError, OSError, RuntimeError):
        pass
    return None


def advanced_snapshot() -> dict:
    # A leitura local do Libre Hardware Monitor tem preferência sobre psutil:
    # no Windows, psutil geralmente não consegue acessar os sensores da CPU.
    libre = read_cpu_temperature()
    fallback = _system_temperature() if libre is None else None
    temperature = libre["temperature_c"] if libre else fallback
    source = (
        libre["source"] if libre
        else "Sistema" if fallback is not None
        else None
    )
    sensor = libre["sensor"] if libre else None

    return {
        "network": _network_rates(),
        "processes": _top_processes(),
        "gpu": _gpu_snapshot(),
        "cpu_temperature_c": temperature,
        "cpu_temperature_source": source,
        "cpu_temperature_sensor": sensor,
    }
