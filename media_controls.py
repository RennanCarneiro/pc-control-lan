"""Teclas de multimídia do Windows, sem automação de teclado livre.

Somente play/pause, próxima e anterior; essas teclas são repassadas à
sessão interativa e o aplicativo de mídia decide se irá reagir.
"""
from __future__ import annotations

import ctypes
import sys
import threading
import time

MEDIA_KEYS = {
    "play-pause": 0xB3,
    "next": 0xB0,
    "previous": 0xB1,
}
_LOCK = threading.Lock()
_LAST_ACTION = 0.0


class MediaUnavailable(RuntimeError):
    pass


def media_command(action: str) -> None:
    """Envia uma tecla de mídia predefinida; nenhuma tecla arbitrária é aceita."""
    global _LAST_ACTION
    if action not in MEDIA_KEYS:
        raise ValueError("Comando de mídia não permitido.")
    if sys.platform != "win32":
        raise MediaUnavailable("Comandos de mídia disponíveis apenas no Windows.")

    with _LOCK:
        now = time.monotonic()
        if now - _LAST_ACTION < 0.25:
            raise MediaUnavailable("Aguarde um instante antes do próximo comando.")

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        send_key = user32.keybd_event
        send_key.argtypes = (ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_ulong, ctypes.c_ulong)
        send_key.restype = None
        virtual_key = MEDIA_KEYS[action]
        send_key(virtual_key, 0, 0, 0)
        send_key(virtual_key, 0, 0x0002, 0)  # KEYEVENTF_KEYUP
        _LAST_ACTION = now
