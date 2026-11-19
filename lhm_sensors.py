"""Leitura opcional da temperatura da CPU no Libre Hardware Monitor (LHM).

LHM 0.9.5+ deixou de fornecer os sensores por WMI. O painel usa somente
HTTP local (127.0.0.1) e exclusivamente GET /data.json. Nunca encaminha
o JSON completo para o iPhone nem executa comandos recebidos do LHM.

O usuário deve configurar o servidor do LHM para não ficar exposto na LAN:
preferencialmente bind em loopback; senão, bloquear a porta no Firewall.
"""
from __future__ import annotations

import http.client
import json
import math
import os
import re
import sys

_DEFAULT_PORT = 8085
_MAX_PAYLOAD_BYTES = 1024 * 1024
_HTTP_TIMEOUT_SECONDS = 1.8
_CPU_HARDWARE_PREFIXES = ("/amdcpu/", "/intelcpu/", "/cpu/")


def _port() -> int:
    """Permite trocar somente a porta; host permanece fixo em loopback."""
    try:
        port = int(os.getenv("PC_CONTROL_LHM_PORT", str(_DEFAULT_PORT)))
    except (TypeError, ValueError):
        return _DEFAULT_PORT
    return port if 1024 <= port <= 65535 else _DEFAULT_PORT


def _temperature_c(value) -> float | None:
    """Aceita 42.7, '42,7 °C', '100 °F'; rejeita unidades e números inválidos."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        degrees = float(value)
    elif isinstance(value, str):
        clean = value.strip()
        match = re.fullmatch(r"(-?\d+(?:[.,]\d+)?)\s*(?:°\s*([CF]))?", clean, re.I)
        if not match:
            return None
        degrees = float(match.group(1).replace(",", "."))
        if (match.group(2) or "C").upper() == "F":
            degrees = (degrees - 32) * (5 / 9)
    else:
        return None

    if not math.isfinite(degrees) or not 0 <= degrees <= 125:
        return None
    return round(degrees, 1)


def _cpu_hardware(node: dict) -> bool:
    identifier = str(node.get("HardwareId", "")).lower()
    icon = str(node.get("ImageURL", "")).lower().replace("\\", "/")
    return (
        identifier.startswith(_CPU_HARDWARE_PREFIXES)
        or icon.endswith("/cpu.png")
        or icon == "cpu.png"
    )


def _priority(name: str) -> int:
    name = name.lower()
    if "package" in name:
        return 0
    if "tctl" in name or "tdie" in name:
        return 1
    if "average" in name and "core" in name:
        return 2
    if "core max" in name or "max core" in name:
        return 3
    if "ccd" in name:
        return 4
    if "core" in name:
        return 5
    return 9


def select_cpu_sensor(payload: object) -> dict | None:
    """Escolhe um sensor que pertença à CPU, nunca GPU ou placa-mãe.

    Prioriza CPU Package/Tctl/Tdie, depois média de núcleos e sensores
    individuais. O SensorId/HardwareId ou o ícone de hardware CPU
    vincula a medição ao processador.
    """
    if not isinstance(payload, dict):
        return None

    best: tuple[int, int, dict] | None = None
    pending = [(payload, False)]
    scanned = 0

    while pending and scanned < 1000:
        node, cpu_parent = pending.pop()
        if not isinstance(node, dict):
            continue
        scanned += 1
        path = str(node.get("SensorId", "")).lower()
        cpu_context = cpu_parent or _cpu_hardware(node)
        own_cpu_sensor = path.startswith(_CPU_HARDWARE_PREFIXES)

        if str(node.get("Type", "")).lower() == "temperature":
            if cpu_context or own_cpu_sensor:
                temperature = _temperature_c(node.get("Value"))
                if temperature is None:
                    temperature = _temperature_c(node.get("RawValue"))
                if temperature is not None:
                    name = str(node.get("Text", "")).strip()[:80] or "CPU"
                    # Preferir sensor com ID explícito; nome 'CPU' genérico
                    # da placa-mãe não passa no filtro de identificação.
                    rank = _priority(name)
                    quality = 0 if own_cpu_sensor else 1
                    candidate = (rank, quality, {
                        "temperature_c": temperature,
                        "sensor": name,
                        "source": "Libre Hardware Monitor",
                    })
                    if best is None or candidate[:2] < best[:2]:
                        best = candidate

        children = node.get("Children")
        if isinstance(children, list):
            for child in children[:200]:
                if isinstance(child, dict):
                    pending.append((child, cpu_context))

    return best[2] if best else None


def read_cpu_temperature() -> dict | None:
    """Consulta exclusivamente 127.0.0.1, sem proxies, redirects ou URL livre."""
    if sys.platform != "win32":
        return None
    connection = http.client.HTTPConnection(
        "127.0.0.1", _port(), timeout=_HTTP_TIMEOUT_SECONDS
    )
    try:
        connection.request("GET", "/data.json", headers={"Accept": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            return None
        body = response.read(_MAX_PAYLOAD_BYTES + 1)
        if len(body) > _MAX_PAYLOAD_BYTES:
            return None
        payload = json.loads(body.decode("utf-8-sig"))
        return select_cpu_sensor(payload)
    except (OSError, ValueError, UnicodeError, http.client.HTTPException):
        return None
    finally:
        connection.close()


if __name__ == "__main__":
    # Diagnóstico local e não sensível; nunca mostra todo o inventário.
    reading = read_cpu_temperature()
    if reading:
        print(f"{reading['sensor']}: {reading['temperature_c']} °C ({reading['source']})")
    else:
        print("Sem temperatura de CPU. Confira LHM > Remote Web Server > Run, "
              "porta 8085 e 127.0.0.1, além da presença do sensor CPU no programa.")
