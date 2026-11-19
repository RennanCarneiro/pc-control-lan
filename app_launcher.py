"""Inicialização restrita de aplicativos locais do Windows.

A API só aceita os IDs presentes em APPROVED_APPS; nenhum argumento, comando,
URL ou caminho vindo do celular é executado. Caminhos alternativos podem
ser configurados pelo DONO DO PC em .env, nunca pela API remota.
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path


class ApplicationUnavailable(RuntimeError):
    """Aplicativo aprovado não encontrado ou não pôde ser aberto."""


class LaunchRateLimited(RuntimeError):
    """Evita aberturas repetidas por toques rápidos."""


@dataclass(frozen=True)
class AppSpec:
    label: str
    executable: str
    locations: tuple[tuple[str, str], ...]


APPROVED_APPS: dict[str, AppSpec] = {
    "vscode": AppSpec(
        "Visual Studio Code",
        "Code.exe",
        (
            ("LOCALAPPDATA", "Programs/Microsoft VS Code/Code.exe"),
            ("ProgramFiles", "Microsoft VS Code/Code.exe"),
            ("ProgramFiles(x86)", "Microsoft VS Code/Code.exe"),
        ),
    ),
    "spotify": AppSpec(
        "Spotify",
        "Spotify.exe",
        (
            ("APPDATA", "Spotify/Spotify.exe"),
            ("LOCALAPPDATA", "Microsoft/WindowsApps/Spotify.exe"),
        ),
    ),
    "chrome": AppSpec(
        "Google Chrome",
        "chrome.exe",
        (
            ("ProgramFiles", "Google/Chrome/Application/chrome.exe"),
            ("ProgramFiles(x86)", "Google/Chrome/Application/chrome.exe"),
            ("LOCALAPPDATA", "Google/Chrome/Application/chrome.exe"),
        ),
    ),
    "edge": AppSpec(
        "Microsoft Edge",
        "msedge.exe",
        (
            ("ProgramFiles(x86)", "Microsoft/Edge/Application/msedge.exe"),
            ("ProgramFiles", "Microsoft/Edge/Application/msedge.exe"),
        ),
    ),
    "notepad": AppSpec(
        "Bloco de Notas",
        "notepad.exe",
        (
            ("WINDIR", "System32/notepad.exe"),
            ("SystemRoot", "System32/notepad.exe"),
        ),
    ),
}

_LAUNCH_LOCK = threading.Lock()
_LAST_LAUNCH: dict[str, float] = {}
_LAUNCH_INTERVAL_SECONDS = 4.0


def _registered_path(executable: str):
    """Consulta App Paths do Windows; não usa PATH nem shell."""
    try:
        import winreg
    except ImportError:
        return

    subkey = rf"Software\Microsoft\Windows\CurrentVersion\App Paths\{executable}"
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for registry_view in (0, winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ | registry_view) as key:
                    value, _ = winreg.QueryValueEx(key, "")
                if not isinstance(value, str):
                    continue
                path = Path(os.path.expandvars(value.strip().strip('"')))
                if path.is_absolute() and path.name.casefold() == executable.casefold():
                    yield path
            except OSError:
                continue


def resolve_app(app_id: str) -> Path | None:
    """Retorna um executável existente de um ID aprovado, nunca vindo da API."""
    spec = APPROVED_APPS.get(app_id)
    if spec is None:
        return None
    if sys.platform != "win32":
        return None

    # Ex.: PC_CONTROL_APP_SPOTIFY=C:\Program Files\Spotify\Spotify.exe
    override = os.environ.get(f"PC_CONTROL_APP_{app_id.upper()}", "").strip().strip('"')
    if override:
        path = Path(os.path.expandvars(override)).expanduser()
        return path if path.is_absolute() and path.is_file() and path.suffix.lower() == ".exe" else None

    for path in _registered_path(spec.executable):
        if path.is_file():
            return path

    for root_name, relative_path in spec.locations:
        root = os.environ.get(root_name)
        if root:
            candidate = Path(root) / relative_path
            if candidate.is_file():
                return candidate
    return None


def list_approved_apps() -> list[dict]:
    return [
        {"id": app_id, "name": spec.label, "available": resolve_app(app_id) is not None}
        for app_id, spec in APPROVED_APPS.items()
    ]


def launch_approved_app(app_id: str) -> str:
    """Inicia um .exe aprovado sem shell, parâmetros ou caminho remoto."""
    if app_id not in APPROVED_APPS:
        raise KeyError(app_id)

    path = resolve_app(app_id)
    if path is None:
        raise ApplicationUnavailable("Aplicativo não encontrado neste Windows.")

    # Serializa aberturas para evitar múltiplas janelas por toques repetidos.
    with _LAUNCH_LOCK:
        now = time.monotonic()
        if now - _LAST_LAUNCH.get(app_id, float("-inf")) < _LAUNCH_INTERVAL_SECONDS:
            raise LaunchRateLimited("Comando enviado recentemente. Aguarde alguns segundos.")
        try:
            subprocess.Popen(
                [str(path)],
                cwd=str(path.parent),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                shell=False,
                close_fds=True,
            )
        except OSError as exc:
            raise ApplicationUnavailable("Não foi possível iniciar este aplicativo no ECHO.") from exc
        _LAST_LAUNCH[app_id] = now

    return APPROVED_APPS[app_id].label
