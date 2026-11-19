"""Informações de espaço em discos locais, sem leitura de arquivos."""
from __future__ import annotations

import os
import psutil


def storage_snapshot() -> list[dict]:
    drives = []
    seen = set()
    for partition in psutil.disk_partitions(all=False):
        root = str(partition.mountpoint)
        if os.name == "nt":
            if len(root) < 2 or root[1] != ":":
                continue
            letter = root[:2].upper()
            if letter in seen:
                continue
            # volumes removíveis/CD sem mídia podem falhar; ignore.
            label = letter
            seen.add(letter)
        else:
            label = root
            if label in seen:
                continue
            seen.add(label)
        try:
            usage = psutil.disk_usage(root)
        except (OSError, PermissionError):
            continue
        total = int(usage.total)
        if total <= 0:
            continue
        free = int(usage.free)
        used = int(usage.used)
        percent = float(usage.percent)
        drives.append({
            "drive": label,
            "total_gb": round(total / 1024**3, 1),
            "free_gb": round(free / 1024**3, 1),
            "used_gb": round(used / 1024**3, 1),
            "used_percent": round(percent, 1),
            "warning": percent >= 90 or (free < 10 * 1024**3 and percent >= 80),
        })
    return sorted(drives, key=lambda item: item["drive"])[:24]
