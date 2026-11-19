"""Controles nativos do Windows para áudio e suspensão.

O módulo não depende da pycaw na inicialização: ela é opcional e carregada
apenas quando um endpoint de áudio é acessado. Nunca expor essas funções
diretamente na rede; a API FastAPI autentica todas as requisições.
"""

from __future__ import annotations

import ctypes
import sys
from contextlib import contextmanager


class AudioUnavailable(RuntimeError):
    """Driver de áudio ou biblioteca não disponível neste processo."""


@contextmanager
def audio_endpoint():
    """Abre o endpoint Core Audio na thread atual e balanceia a sessão COM."""
    if sys.platform != "win32":
        raise AudioUnavailable("Controles de áudio disponíveis somente no Windows.")

    try:
        import comtypes
        from pycaw.pycaw import AudioUtilities
    except (ImportError, OSError) as exc:
        raise AudioUnavailable("Instale a dependência opcional pycaw no ambiente virtual.") from exc

    comtypes.CoInitialize()
    try:
        speakers = AudioUtilities.GetSpeakers()
        if speakers is None:
            raise AudioUnavailable("Nenhum dispositivo de saída de áudio disponível.")
        endpoint = speakers.EndpointVolume
        if endpoint is None:
            raise AudioUnavailable("Não foi possível acessar o volume do Windows.")
        yield endpoint
    except AudioUnavailable:
        raise
    except Exception as exc:
        raise AudioUnavailable("Não foi possível acessar o áudio padrão do Windows.") from exc
    finally:
        comtypes.CoUninitialize()


def _volume_snapshot(endpoint) -> dict:
    level = max(0, min(100, round(endpoint.GetMasterVolumeLevelScalar() * 100)))
    return {"level": level, "muted": bool(endpoint.GetMute())}


def get_volume_state() -> dict:
    with audio_endpoint() as endpoint:
        return _volume_snapshot(endpoint)


def change_volume(action: str) -> dict:
    """Comandos limitados a +/-5% e alternância de mudo."""
    if action not in {"up", "down", "toggle-mute"}:
        raise ValueError("Ação de volume inválida.")

    with audio_endpoint() as endpoint:
        if action == "toggle-mute":
            endpoint.SetMute(0 if endpoint.GetMute() else 1, None)
        else:
            delta = 0.05 if action == "up" else -0.05
            current = float(endpoint.GetMasterVolumeLevelScalar())
            endpoint.SetMasterVolumeLevelScalar(max(0.0, min(1.0, current + delta)), None)
            if action == "up" and endpoint.GetMute():
                endpoint.SetMute(0, None)
        return _volume_snapshot(endpoint)


def suspend_windows() -> None:
    """Solicita suspensão sem desabilitar eventos de despertar (incluindo WoL)."""
    if sys.platform != "win32":
        raise OSError("Suspensão disponível somente no Windows.")

    dll = ctypes.WinDLL("PowrProf", use_last_error=True)
    suspend = dll.SetSuspendState
    # BOOLEAN (Win32) = unsigned char, não BOOL de 32 bits.
    suspend.argtypes = (ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_ubyte)
    suspend.restype = ctypes.c_ubyte
    if not suspend(0, 0, 0):  # Hibernate=False, Force=False, WakeEventsDisabled=False
        error_code = ctypes.get_last_error()
        raise OSError(error_code, "O Windows recusou a solicitação de suspensão.")
