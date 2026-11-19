"""Histórico de desempenho local (SQLite), coletado enquanto o servidor roda.

Uma amostra/minuto, retenção máxima de 24 horas. Não guarda conteúdo de
arquivos, nomes de processos ou atividade do navegador.
"""
from __future__ import annotations

import logging
from contextlib import closing
import sqlite3
import threading
import time
from pathlib import Path

import psutil

from lhm_sensors import read_cpu_temperature
from monitoring import _gpu_snapshot

LOGGER = logging.getLogger("pc-control")


class TelemetryHistory:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def _connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        return sqlite3.connect(self.path, timeout=10)

    def initialize(self) -> None:
        with self._lock:
            with closing(self._connect()) as connection, connection:
                connection.execute(
                    """CREATE TABLE IF NOT EXISTS telemetry (
                        timestamp INTEGER PRIMARY KEY,
                        cpu REAL NOT NULL,
                        ram REAL NOT NULL,
                        gpu REAL,
                        cpu_temp REAL
                    )"""
                )
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS idx_telemetry_time ON telemetry(timestamp)"
                )

    def sample_once(self) -> dict:
        cpu = max(0.0, min(100.0, float(psutil.cpu_percent(interval=None))))
        ram = max(0.0, min(100.0, float(psutil.virtual_memory().percent)))
        gpu_data = _gpu_snapshot()
        gpu = gpu_data.get("utilization_percent") if gpu_data else None
        sensor = read_cpu_temperature()
        cpu_temp = sensor.get("temperature_c") if sensor else None
        now = int(time.time())
        with self._lock:
            with closing(self._connect()) as connection, connection:
                connection.execute(
                    "INSERT OR REPLACE INTO telemetry(timestamp,cpu,ram,gpu,cpu_temp) "
                    "VALUES (?,?,?,?,?)",
                    (now, round(cpu, 1), round(ram, 1), gpu, cpu_temp),
                )
                connection.execute(
                    "DELETE FROM telemetry WHERE timestamp < ?", (now - 86400,)
                )
        return {"timestamp": now, "cpu": round(cpu, 1), "ram": round(ram, 1),
                "gpu": gpu, "cpu_temp": cpu_temp}

    def history(self, hours: int = 6) -> list[dict]:
        if not isinstance(hours, int) or not 1 <= hours <= 24:
            raise ValueError("Intervalo permitido: de 1 a 24 horas.")
        with self._lock:
            with closing(self._connect()) as connection, connection:
                rows = connection.execute(
                    "SELECT timestamp,cpu,ram,gpu,cpu_temp FROM telemetry "
                    "WHERE timestamp >= ? ORDER BY timestamp",
                    (int(time.time()) - hours * 3600,),
                ).fetchall()
        # Mantém no máximo 300 pontos, inclusive primeira e última leitura.
        if len(rows) > 300:
            step = (len(rows) - 1) / 299
            rows = [rows[round(i * step)] for i in range(300)]
        return [
            {"timestamp": r[0], "cpu": r[1], "ram": r[2],
             "gpu": r[3], "cpu_temp": r[4]}
            for r in rows
        ]

    def _loop(self):
        psutil.cpu_percent(interval=None)
        while not self._stop.is_set():
            try:
                self.sample_once()
            except (OSError, ValueError, sqlite3.DatabaseError):
                LOGGER.exception("Falha no registro local de telemetria")
            if self._stop.wait(60):
                break

    def start(self) -> None:
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self.initialize()
            self._stop.clear()
            self._thread = threading.Thread(
                target=self._loop, name="PCControlTelemetry", daemon=True
            )
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=6)
            self._thread = None
