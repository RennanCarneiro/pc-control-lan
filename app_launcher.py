"""Inicialização restrita de aplicativos locais do Windows.

A API só aceita os IDs presentes em APPROVED_APPS; nenhum argumento, comando,
URL ou caminho vindo do celular é executado. Caminhos alternativos podem
ser configurados pelo DONO DO PC em .env, nunca pela API remota.
"""

from __future__ import annotations

import ctypes
import json
import ntpath
import os
import subprocess
import sys
import threading
import time
from ctypes import wintypes

import psutil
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
    aumid: str | None = None
    steam_game_id: str | None = None
    closeable: bool = True
    extra_paths: tuple[str, ...] = ()
    category: str = "Outros"


APPROVED_APPS: dict[str, AppSpec] = {
    "vscode": AppSpec(
        "Visual Studio Code",
        "Code.exe",
        (
            ("LOCALAPPDATA", "Programs/Microsoft VS Code/Code.exe"),
            ("ProgramFiles", "Microsoft VS Code/Code.exe"),
            ("ProgramFiles(x86)", "Microsoft VS Code/Code.exe"),
        ),
        category="Desenvolvimento",
    ),
    "spotify": AppSpec(
        "Spotify",
        "Spotify.exe",
        (
            ("APPDATA", "Spotify/Spotify.exe"),
            ("LOCALAPPDATA", "Microsoft/WindowsApps/Spotify.exe"),
        ),
        aumid="SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify",
        closeable=False, category="Mídia",
    ),
    "chrome": AppSpec(
        "Google Chrome",
        "chrome.exe",
        (
            ("ProgramFiles", "Google/Chrome/Application/chrome.exe"),
            ("ProgramFiles(x86)", "Google/Chrome/Application/chrome.exe"),
            ("LOCALAPPDATA", "Google/Chrome/Application/chrome.exe"),
        ),
        category="Navegadores",
    ),
    "edge": AppSpec(
        "Microsoft Edge",
        "msedge.exe",
        (
            ("ProgramFiles(x86)", "Microsoft/Edge/Application/msedge.exe"),
            ("ProgramFiles", "Microsoft/Edge/Application/msedge.exe"),
        ),
        category="Navegadores",
    ),
    "discord": AppSpec(
        "Discord",
        "Discord.exe",
        (
            ("LOCALAPPDATA", "Discord/app-*/Discord.exe"),
        ),
        category="Comunicação",
    ),
    "steam": AppSpec(
        "Steam",
        "steam.exe",
        (
            ("ProgramFiles(x86)", "Steam/steam.exe"),
            ("ProgramFiles", "Steam/steam.exe"),
        ),
        category="Jogos",
    ),
    "firefox": AppSpec(
        "Mozilla Firefox",
        "firefox.exe",
        (
            ("ProgramFiles", "Mozilla Firefox/firefox.exe"),
            ("ProgramFiles(x86)", "Mozilla Firefox/firefox.exe"),
        ),
        category="Navegadores",
    ),
    "vlc": AppSpec(
        "VLC Media Player",
        "vlc.exe",
        (
            ("ProgramFiles", "VideoLAN/VLC/vlc.exe"),
            ("ProgramFiles(x86)", "VideoLAN/VLC/vlc.exe"),
        ),
        category="Mídia",
    ),
    # Programas Win32 identificados no inventário do ECHO.
    "brave": AppSpec(
        "Brave", "brave.exe",
        (("ProgramFiles", "BraveSoftware/Brave-Browser/Application/brave.exe"),
         ("ProgramFiles(x86)", "BraveSoftware/Brave-Browser/Application/brave.exe"),
         ("LOCALAPPDATA", "BraveSoftware/Brave-Browser/Application/brave.exe")),
        aumid="Brave", category="Navegadores",
    ),
    "dbeaver": AppSpec(
        "DBeaver", "dbeaver.exe",
        (("LOCALAPPDATA", "DBeaver/dbeaver.exe"),
         ("ProgramFiles", "DBeaver/dbeaver.exe")),
        category="Desenvolvimento",
    ),
    "docker": AppSpec(
        "Docker Desktop", "Docker Desktop.exe",
        (("ProgramFiles", "Docker/Docker/Docker Desktop.exe"),
         ("ProgramFiles", "Docker/Docker/frontend/Docker Desktop.exe")),
        aumid="Docker.DockerForWindows.Settings", closeable=False,
        category="Desenvolvimento",
    ),
    "fluxer": AppSpec(
        "Fluxer", "Fluxer.exe",
        (("LOCALAPPDATA", "Programs/Fluxer/Fluxer.exe"),
         ("LOCALAPPDATA", "Fluxer/Fluxer.exe")),
        aumid="velopack.fluxer_desktop", category="Comunicação",
    ),
    "krita": AppSpec(
        "Krita", "krita.exe",
        (("ProgramFiles", "Krita (x64)/bin/krita.exe"),
         ("ProgramFiles", "Krita/bin/krita.exe")),
        extra_paths=(r"D:\Krita (x64)\bin\krita.exe",),
        category="Criação",
    ),
    "libreoffice": AppSpec(
        "LibreOffice", "soffice.exe",
        (("ProgramFiles", "LibreOffice/program/soffice.exe"),
         ("ProgramFiles(x86)", "LibreOffice/program/soffice.exe")),
        aumid="TheDocumentFoundation.LibreOffice.Startcenter",
        closeable=False, category="Escritório",
    ),
    "lowriter": AppSpec(
        "LibreOffice Writer", "swriter.exe",
        (("ProgramFiles", "LibreOffice/program/swriter.exe"),),
        aumid="TheDocumentFoundation.LibreOffice.Writer",
        closeable=False, category="Escritório",
    ),
    "localc": AppSpec(
        "LibreOffice Calc", "scalc.exe",
        (("ProgramFiles", "LibreOffice/program/scalc.exe"),),
        aumid="TheDocumentFoundation.LibreOffice.Calc",
        closeable=False, category="Escritório",
    ),
    "loimpress": AppSpec(
        "LibreOffice Impress", "simpress.exe",
        (("ProgramFiles", "LibreOffice/program/simpress.exe"),),
        aumid="TheDocumentFoundation.LibreOffice.Impress",
        closeable=False, category="Escritório",
    ),
    "lodraw": AppSpec(
        "LibreOffice Draw", "sdraw.exe",
        (("ProgramFiles", "LibreOffice/program/sdraw.exe"),),
        aumid="TheDocumentFoundation.LibreOffice.Draw",
        closeable=False, category="Escritório",
    ),
    "lobase": AppSpec(
        "LibreOffice Base", "sbase.exe",
        (("ProgramFiles", "LibreOffice/program/sbase.exe"),),
        aumid="TheDocumentFoundation.LibreOffice.Base",
        closeable=False, category="Escritório",
    ),
    "lomath": AppSpec(
        "LibreOffice Math", "smath.exe",
        (("ProgramFiles", "LibreOffice/program/smath.exe"),),
        aumid="TheDocumentFoundation.LibreOffice.Math",
        closeable=False, category="Escritório",
    ),
    "matlab": AppSpec(
        "MATLAB R2026b", "matlab.exe",
        (("ProgramFiles", "MATLAB/R2026b/bin/matlab.exe"),),
        aumid="Mathworks.MATLAB.MATLAB.R2026b",
        category="Desenvolvimento",
    ),
    "nvidiaapp": AppSpec(
        "NVIDIA App", "NVIDIA App.exe",
        (("ProgramFiles", "NVIDIA Corporation/NVIDIA App/NVIDIA App.exe"),
         ("ProgramFiles", "NVIDIA Corporation/NVIDIA App/CEF/NVIDIA App.exe")),
        aumid="com.nvidia.nvapp", closeable=False, category="Utilitários",
    ),
    "onedrive": AppSpec(
        "OneDrive", "OneDrive.exe",
        (("LOCALAPPDATA", "Microsoft/OneDrive/OneDrive.exe"),
         ("ProgramFiles", "Microsoft OneDrive/OneDrive.exe"),
         ("ProgramFiles(x86)", "Microsoft OneDrive/OneDrive.exe")),
        aumid="Microsoft.SkyDrive.Desktop", closeable=False,
        category="Escritório",
    ),
    "positron": AppSpec(
        "Positron", "Positron.exe",
        (("LOCALAPPDATA", "Programs/Positron/Positron.exe"),
         ("LOCALAPPDATA", "Positron/Positron.exe")),
        aumid="Posit.Positron", category="Desenvolvimento",
    ),
    "qbittorrent": AppSpec(
        "qBittorrent", "qbittorrent.exe",
        (("ProgramFiles", "qBittorrent/qbittorrent.exe"),),
        extra_paths=(r"D:\qBittorrent\qbittorrent.exe",),
        category="Utilitários",
    ),
    "hydra": AppSpec(
        "Hydra", "Hydra.exe",
        (("LOCALAPPDATA", "Programs/Hydra/Hydra.exe"),
         ("LOCALAPPDATA", "Hydra/Hydra.exe"),
         ("ProgramFiles", "Hydra/Hydra.exe")),
        aumid="gg.hydralauncher.hydra",
        category="Jogos",
    ),
    "riot": AppSpec(
        "Riot Client", "RiotClientServices.exe",
        (("ProgramFiles", "Riot Games/Riot Client/RiotClientServices.exe"),),
        extra_paths=(r"C:\Riot Games\Riot Client\RiotClientServices.exe",),
        closeable=False, category="Jogos",
    ),
    "rockstar": AppSpec(
        "Rockstar Games Launcher", "Launcher.exe",
        (("ProgramFiles", "Rockstar Games/Launcher/Launcher.exe"),
         ("ProgramFiles(x86)", "Rockstar Games/Launcher/Launcher.exe")),
        closeable=False, category="Jogos",
    ),
    "gitgui": AppSpec(
        "Git GUI", "git-gui.exe",
        (("ProgramFiles", "Git/cmd/git-gui.exe"),
         ("ProgramFiles", "Git/mingw64/bin/git-gui.exe")),
        closeable=False, category="Desenvolvimento",
    ),
    "mediaplayer": AppSpec(
        "Windows Media Player", "wmplayer.exe",
        (("ProgramFiles", "Windows Media Player/wmplayer.exe"),
         ("ProgramFiles(x86)", "Windows Media Player/wmplayer.exe")),
        aumid="Microsoft.Windows.MediaPlayer32",
        category="Mídia",
    ),
    # Aplicativos da Microsoft Store; só abrir. Processos de host são compartilhados
    # e não seria seguro fechá-los por nome de executável.
    "chatgpt": AppSpec("ChatGPT", "", (),
        aumid="OpenAI.Codex_2p2nqsd0c76g0!App", closeable=False, category="Escritório"),
    "whatsapp": AppSpec("WhatsApp", "", (),
        aumid="5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App", closeable=False, category="Comunicação"),
    "calculator": AppSpec("Calculadora", "", (),
        aumid="Microsoft.WindowsCalculator_8wekyb3d8bbwe!App", closeable=False, category="Utilitários"),
    "clock": AppSpec("Relógio", "", (),
        aumid="Microsoft.WindowsAlarms_8wekyb3d8bbwe!App", closeable=False, category="Utilitários"),
    "paint": AppSpec("Paint", "", (),
        aumid="Microsoft.Paint_8wekyb3d8bbwe!App", closeable=False, category="Criação"),
    "snipping": AppSpec("Ferramenta de Captura", "", (),
        aumid="Microsoft.ScreenSketch_8wekyb3d8bbwe!App", closeable=False, category="Utilitários"),
    "photos": AppSpec("Fotos", "", (),
        aumid="Microsoft.OneDrive.Photos_8wekyb3d8bbwe!OneDrive.App",
        closeable=False, category="Mídia"),
    "clipchamp": AppSpec("Clipchamp", "", (),
        aumid="Clipchamp.Clipchamp_yxz26nhyzhsrt!App", closeable=False, category="Criação"),
    "speedtest": AppSpec("Speedtest", "", (),
        aumid="Ookla.SpeedtestbyOokla_43tkc6nmykmb6!App",
        closeable=False, category="Utilitários"),
    "xbox": AppSpec("Xbox", "", (),
        aumid="Microsoft.GamingApp_8wekyb3d8bbwe!Microsoft.Xbox.App",
        closeable=False, category="Jogos"),
    "gamebar": AppSpec("Xbox Game Bar", "", (),
        aumid="Microsoft.XboxGamingOverlay_8wekyb3d8bbwe!App",
        closeable=False, category="Jogos"),
    # Jogos com Steam AppID presente no inventário. Sempre via Steam;
    # nunca recebe URL arbitrária e não permite fechar o jogo remotamente.
    "game_castlevania": AppSpec("Castlevania Anniversary Collection", "", (),
        steam_game_id="1018010", closeable=False, category="Jogos"),
    "game_metalgear": AppSpec("METAL GEAR RISING", "", (),
        steam_game_id="235460", closeable=False, category="Jogos"),
    "game_rdr2": AppSpec("Red Dead Redemption 2", "", (),
        steam_game_id="1174180", closeable=False, category="Jogos"),
    "game_ror2": AppSpec("Risk of Rain 2", "", (),
        steam_game_id="632360", closeable=False, category="Jogos"),
    "game_skyrim": AppSpec("Skyrim Special Edition", "", (),
        steam_game_id="489830", closeable=False, category="Jogos"),
    "game_witcher3": AppSpec("The Witcher 3", "", (),
        steam_game_id="292030", closeable=False, category="Jogos"),
    "notepad": AppSpec(
        "Bloco de Notas",
        "notepad.exe",
        (
            ("WINDIR", "System32/notepad.exe"),
            ("SystemRoot", "System32/notepad.exe"),
        ),
        category="Escritório",
    ),
}

_LAUNCH_LOCK = threading.Lock()
_LAST_LAUNCH: dict[str, float] = {}
_LAUNCH_INTERVAL_SECONDS = 4.0
_LAST_CLOSE: dict[str, float] = {}
_CLOSE_INTERVAL_SECONDS = 4.0
_START_APPS_LOCK = threading.Lock()
_START_APPS_CACHE: set[str] = set()
_START_APPS_CACHE_UNTIL = 0.0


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
    if spec is None or not spec.executable or sys.platform != "win32":
        return None

    # Ex.: PC_CONTROL_APP_SPOTIFY=C:\Program Files\Spotify\Spotify.exe
    override = os.environ.get(f"PC_CONTROL_APP_{app_id.upper()}", "").strip().strip('"')
    if override:
        path = Path(os.path.expandvars(override)).expanduser()
        return path if (path.is_absolute() and path.is_file()
                        and path.name.casefold() == spec.executable.casefold()) else None

    for path in _registered_path(spec.executable):
        if path.is_file():
            return path

    for root_name, relative_path in spec.locations:
        root = os.environ.get(root_name)
        if root:
            base = Path(root)
            candidates = (base.glob(relative_path) if "*" in relative_path
                          else (base / relative_path,))
            for candidate in candidates:
                if candidate.is_file() and candidate.name.casefold() == spec.executable.casefold():
                    return candidate
    for absolute in spec.extra_paths:
        candidate = Path(absolute)
        if candidate.is_absolute() and candidate.is_file() and candidate.name.casefold() == spec.executable.casefold():
            return candidate
    return None


def _installed_aumids() -> set[str]:
    """Consulta IDs registrados no Menu Iniciar. Cache breve, só leitura.

    Os IDs são usados apenas para comparação com constantes aprovadas no código.
    Nenhum texto de origem remota é incorporado ao comando PowerShell.
    """
    global _START_APPS_CACHE, _START_APPS_CACHE_UNTIL
    if sys.platform != "win32":
        return set()
    now = time.monotonic()
    with _START_APPS_LOCK:
        if now < _START_APPS_CACHE_UNTIL:
            return _START_APPS_CACHE.copy()

        system_root = os.environ.get("SystemRoot", r"C:\Windows")
        powershell = Path(system_root) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        if not powershell.is_file():
            _START_APPS_CACHE = set()
            _START_APPS_CACHE_UNTIL = now + 20
            return set()
        try:
            process = subprocess.run(
                [
                    str(powershell), "-NoProfile", "-NonInteractive",
                    "-Command",
                    "Get-StartApps | Select-Object -ExpandProperty AppID | ConvertTo-Json -Compress",
                ],
                capture_output=True, text=True, timeout=12, shell=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                check=False,
            )
            if process.returncode != 0:
                raise OSError("Falha ao consultar os aplicativos do Windows.")
            result = json.loads(process.stdout.strip() or "[]")
            if isinstance(result, str):
                result = [result]
            if not isinstance(result, list):
                raise ValueError("Resposta inválida de Get-StartApps.")
            _START_APPS_CACHE = {entry for entry in result if isinstance(entry, str)}
        except (OSError, ValueError, subprocess.TimeoutExpired):
            _START_APPS_CACHE = set()
        _START_APPS_CACHE_UNTIL = now + 30
        return _START_APPS_CACHE.copy()


def app_available(app_id: str, aumids: set[str] | None = None) -> bool:
    """Win32, AUMID do Menu Iniciar, ou jogo predefinido iniciado via Steam."""
    spec = APPROVED_APPS.get(app_id)
    if spec is None or sys.platform != "win32":
        return False
    if resolve_app(app_id) is not None:
        return True
    if spec.steam_game_id:
        installed = _installed_aumids() if aumids is None else aumids
        return (resolve_app("steam") is not None and
                f"steam://rungameid/{spec.steam_game_id}" in installed)
    if spec.aumid:
        installed = _installed_aumids() if aumids is None else aumids
        return spec.aumid in installed
    return False


def _shell_launch_aumid(aumid: str) -> None:
    """Ativação Shell de um AppUserModelID fixado na allowlist."""
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    shell32.ShellExecuteW.argtypes = (
        wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR,
        wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int,
    )
    shell32.ShellExecuteW.restype = ctypes.c_void_p
    result = shell32.ShellExecuteW(
        None, "open", "shell:AppsFolder\\" + aumid, None, None, 1
    )
    # ShellExecute retorna valores > 32 em caso de sucesso.
    if not result or result <= 32:
        raise ApplicationUnavailable("O Windows não conseguiu ativar este aplicativo.")


def _win32_visible_windows() -> dict[int, list[int]]:
    """Retorna HWNDs de janelas principais visíveis, sem modificá-las."""
    if sys.platform != "win32":
        return {}

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = (callback_type, wintypes.LPARAM)
    user32.EnumWindows.restype = wintypes.BOOL
    user32.IsWindowVisible.argtypes = (wintypes.HWND,)
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.GetWindowTextLengthW.argtypes = (wintypes.HWND,)
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowThreadProcessId.argtypes = (
        wintypes.HWND, ctypes.POINTER(wintypes.DWORD)
    )
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.GetWindow.argtypes = (wintypes.HWND, ctypes.c_uint)
    user32.GetWindow.restype = wintypes.HWND

    results: dict[int, list[int]] = {}

    @callback_type
    def collect(hwnd, _):
        # Sem janelas ocultas, sem janelas filhas/owned ou janelas sem título.
        if not user32.IsWindowVisible(hwnd) or user32.GetWindow(hwnd, 4):
            return True
        if user32.GetWindowTextLengthW(hwnd) <= 0:
            return True
        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value:
            results.setdefault(pid.value, []).append(int(hwnd))
        return True

    if not user32.EnumWindows(collect, 0):
        raise ApplicationUnavailable("Não foi possível consultar as janelas do Windows.")
    return results


def _normalized_executable(path: str | Path) -> str:
    return ntpath.normcase(ntpath.normpath(str(path)))


def _approved_windows() -> dict[str, list[tuple[int, int]]]:
    """Mapeia janelas pela identidade do executável aprovado, nunca apenas nome."""
    windows_by_pid = _win32_visible_windows()
    found: dict[str, list[tuple[int, int]]] = {app_id: [] for app_id in APPROVED_APPS}
    if not windows_by_pid:
        return found

    expected: dict[str, tuple[str, str]] = {}
    for app_id, spec in APPROVED_APPS.items():
        path = resolve_app(app_id)
        if path is not None:
            expected[app_id] = (_normalized_executable(path), spec.executable.casefold())

    for process in psutil.process_iter(attrs=["pid", "exe", "name"]):
        try:
            info = process.info
            pid = info["pid"]
            if pid not in windows_by_pid or not info["exe"] or not info["name"]:
                continue
            executable = _normalized_executable(info["exe"])
            basename = info["name"].casefold()
            for app_id, (known_path, known_basename) in expected.items():
                if executable == known_path and basename == known_basename:
                    found[app_id].extend((pid, hwnd) for hwnd in windows_by_pid[pid])
        except (psutil.AccessDenied, psutil.NoSuchProcess, psutil.ZombieProcess):
            continue
    return found


def list_approved_apps() -> list[dict]:
    windows = _approved_windows()
    aumids = _installed_aumids()
    return [
        {
            "id": app_id,
            "name": spec.label,
            "available": app_available(app_id, aumids),
            "running": bool(windows.get(app_id)),
            "can_close": bool(spec.closeable and resolve_app(app_id) is not None),
            "category": spec.category,
            "kind": ("Steam" if spec.steam_game_id else
                     "Microsoft Store" if spec.aumid and not spec.executable else "Windows"),
        }
        for app_id, spec in APPROVED_APPS.items()
    ]


def close_approved_app(app_id: str) -> tuple[str, int]:
    """Envia WM_CLOSE às janelas principais, sem encerrar processos à força."""
    if app_id not in APPROVED_APPS:
        raise KeyError(app_id)
    if not APPROVED_APPS[app_id].closeable:
        raise ApplicationUnavailable("Este aplicativo só pode ser aberto pelo painel.")
    if sys.platform != "win32":
        raise ApplicationUnavailable("Fechamento disponível somente no Windows.")

    with _LAUNCH_LOCK:
        now = time.monotonic()
        if now - _LAST_CLOSE.get(app_id, float("-inf")) < _CLOSE_INTERVAL_SECONDS:
            raise LaunchRateLimited("Comando enviado recentemente. Aguarde alguns segundos.")

        windows = _approved_windows().get(app_id, [])
        if not windows:
            raise ApplicationUnavailable("Nenhuma janela aberta deste aplicativo foi encontrada.")

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.PostMessageW.argtypes = (
            wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
        )
        user32.PostMessageW.restype = wintypes.BOOL
        user32.GetWindowThreadProcessId.argtypes = (
            wintypes.HWND, ctypes.POINTER(wintypes.DWORD)
        )
        user32.GetWindowThreadProcessId.restype = wintypes.DWORD

        sent = 0
        for pid, hwnd in windows:
            # Revalida PID e executável antes de enviar a mensagem.
            try:
                process = psutil.Process(pid)
                valid = (
                    process.name().casefold() == APPROVED_APPS[app_id].executable.casefold()
                    and _normalized_executable(process.exe())
                    == _normalized_executable(resolve_app(app_id) or "")
                )
            except (psutil.AccessDenied, psutil.NoSuchProcess, psutil.ZombieProcess):
                continue
            if not valid:
                continue
            current_pid = wintypes.DWORD(0)
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(current_pid))
            if current_pid.value != pid:
                continue
            if user32.PostMessageW(hwnd, 0x0010, 0, 0):  # WM_CLOSE
                sent += 1

        if sent == 0:
            raise ApplicationUnavailable("Não foi possível solicitar o fechamento das janelas.")
        _LAST_CLOSE[app_id] = now
        return APPROVED_APPS[app_id].label, sent


def launch_approved_app(app_id: str) -> str:
    """Abre somente programas explicitamente autorizados, sem entrada livre."""
    if app_id not in APPROVED_APPS:
        raise KeyError(app_id)

    spec = APPROVED_APPS[app_id]
    path = resolve_app(app_id)
    aumids = _installed_aumids() if (spec.aumid or spec.steam_game_id) and path is None else set()
    steam_allowed = bool(
        spec.steam_game_id and resolve_app("steam") is not None and
        f"steam://rungameid/{spec.steam_game_id}" in aumids
    )
    if not (path is not None or
            (spec.aumid and spec.aumid in aumids) or steam_allowed):
        raise ApplicationUnavailable("Aplicativo não encontrado neste Windows.")

    with _LAUNCH_LOCK:
        now = time.monotonic()
        if now - _LAST_LAUNCH.get(app_id, float("-inf")) < _LAUNCH_INTERVAL_SECONDS:
            raise LaunchRateLimited("Comando enviado recentemente. Aguarde alguns segundos.")

        try:
            if path is not None:
                # Sem shell, parâmetros ou caminho vindo do iPhone.
                subprocess.Popen(
                    [str(path)], cwd=str(path.parent),
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL, shell=False, close_fds=True,
                )
            elif spec.steam_game_id:
                # Identificador numérico constante cadastrado neste arquivo.
                steam_path = resolve_app("steam")
                if steam_path is None:
                    raise ApplicationUnavailable("Steam não foi encontrado no ECHO.")
                subprocess.Popen(
                    [str(steam_path), "-applaunch", spec.steam_game_id],
                    cwd=str(steam_path.parent),
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL, shell=False, close_fds=True,
                )
            elif spec.aumid:
                _shell_launch_aumid(spec.aumid)
        except OSError as exc:
            raise ApplicationUnavailable("Não foi possível iniciar este aplicativo no ECHO.") from exc

        _LAST_LAUNCH[app_id] = now
    return spec.label
