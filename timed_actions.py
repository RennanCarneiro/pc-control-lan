"""Uma programação local por vez, sem persistência após reiniciar o servidor.

O callback é definido pelo backend e recebe somente enum de ação e IDs
pré-aprovados. Nenhum comando livre ou shell é armazenado.
"""
from __future__ import annotations

import datetime as dt
import secrets
import threading
import time
from typing import Callable


class ScheduleError(ValueError):
    pass


class TimedActions:
    def __init__(self, callback: Callable[[str, list[str]], None]):
        self._callback = callback
        self._lock = threading.Lock()
        self._timer: threading.Timer | None = None
        self._item: dict | None = None

    @staticmethod
    def _timestamp(local_datetime: str) -> float:
        try:
            date = dt.datetime.fromisoformat(local_datetime)
        except (TypeError, ValueError):
            raise ScheduleError("Informe data e hora válidas.") from None
        if date.tzinfo is not None:
            raise ScheduleError("Informe o horário local do ECHO, sem fuso horário.")
        timestamp = date.timestamp()
        seconds = timestamp - time.time()
        if not 45 <= seconds <= 12 * 3600:
            raise ScheduleError("Escolha um horário entre 1 minuto e 12 horas à frente.")
        return timestamp

    def status(self) -> dict:
        with self._lock:
            if self._item is None:
                return {"active": False}
            return {"active": True, "action": self._item["action"],
                    "run_at": self._item["run_at"],
                    "apps": list(self._item["apps"])}

    def create(self, when: str, action: str, apps: list[str]) -> dict:
        if action not in {"shutdown", "suspend", "routine"}:
            raise ScheduleError("Ação não autorizada.")
        if action == "routine":
            if not apps or len(apps) > 4 or len(set(apps)) != len(apps):
                raise ScheduleError("Escolha de 1 a 4 programas distintos para a rotina.")
        elif apps:
            raise ScheduleError("Ações de energia não aceitam aplicativos.")

        timestamp = self._timestamp(when)
        with self._lock:
            if self._item is not None:
                raise ScheduleError("Já há um agendamento ativo. Cancele-o antes.")
            token = secrets.token_hex(12)
            item = {"token": token, "action": action, "run_at": timestamp,
                    "apps": list(apps)}
            timer = threading.Timer(
                max(0.1, timestamp - time.time()), self._execute, args=(token,)
            )
            timer.daemon = True
            self._item = item
            self._timer = timer
            timer.start()
        return self.status()

    def _execute(self, token: str) -> None:
        with self._lock:
            if self._item is None or self._item["token"] != token:
                return
            item = self._item
            self._item = None
            self._timer = None
        # callback roda depois de a programação sair do estado ativo
        self._callback(item["action"], list(item["apps"]))

    def cancel(self) -> bool:
        with self._lock:
            timer = self._timer
            if timer is None or self._item is None:
                return False
            self._timer = None
            self._item = None
            timer.cancel()
            return True

    def stop(self) -> None:
        self.cancel()
