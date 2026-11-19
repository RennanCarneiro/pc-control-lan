"""PC Control LAN: painel local para gerenciar um desktop Windows.

Execute com: python main.py
NUNCA publique esta API diretamente na internet.
"""

from __future__ import annotations

import ctypes
import hashlib
import ipaddress
import logging
from logging.handlers import RotatingFileHandler
import os
import platform
import secrets
import socket
import sqlite3
import subprocess
import sys
import threading
import time
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path

import psutil
import uvicorn
from dotenv import load_dotenv
from fastapi import Cookie, Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from windows_controls import AudioUnavailable, change_volume, get_volume_state, suspend_windows
from media_controls import MEDIA_KEYS, MediaUnavailable, media_command
from monitoring import advanced_snapshot
from storage_status import storage_snapshot
from telemetry_history import TelemetryHistory
from timed_actions import ScheduleError, TimedActions
from device_tools import DeviceUnavailable, capture_desktop_jpeg, monitor_off, write_clipboard_text
from app_launcher import (
    APPROVED_APPS,
    ApplicationUnavailable,
    LaunchRateLimited,
    launch_approved_app,
    close_approved_app,
    list_approved_apps,
)

BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"
PORT = 8765
SESSION_SECONDS = 8 * 60 * 60
COOKIE_NAME = "pc_control_session"
LOGGER = logging.getLogger("pc-control")
SESSIONS: dict[str, float] = {}
FAILED_LOGINS: dict[str, list[float]] = {}
LOGIN_WINDOW_SECONDS = 5 * 60
MAX_FAILED_LOGINS = 8
REMEMBER_SECONDS = 30 * 24 * 60 * 60
DATA_DIR = Path(os.environ.get("LOCALAPPDATA") or (BASE_DIR / ".local")) / "PCControlLAN"
SESSION_DB = DATA_DIR / "remembered_sessions.sqlite3"
HISTORY = TelemetryHistory(DATA_DIR / "telemetry.sqlite3")


def configure_audit_logging() -> None:
    """Logs locais rotativos: somente nomes de comandos, nunca senhas ou tokens."""
    if LOGGER.handlers:
        return
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        DATA_DIR / "audit.log", maxBytes=512 * 1024, backupCount=2,
        encoding="utf-8",
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    LOGGER.addHandler(handler)
    LOGGER.setLevel(logging.INFO)
    LOGGER.propagate = False


def session_digest(token: str) -> str:
    """Nunca guardar o token de acesso em texto puro no SQLite."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


@contextmanager
def session_store():
    """Conexão curta e transacional; fecha mesmo se a operação falhar."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(SESSION_DB, timeout=10)
    try:
        with conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS trusted_sessions (
                    token_hash TEXT PRIMARY KEY,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL
                )"""
            )
            yield conn
    finally:
        conn.close()


def store_trusted_session(token: str) -> None:
    now = int(time.time())
    with session_store() as conn:
        conn.execute("DELETE FROM trusted_sessions WHERE expires_at <= ?", (now,))
        conn.execute(
            "INSERT INTO trusted_sessions (token_hash, created_at, expires_at) VALUES (?, ?, ?)",
            (session_digest(token), now, now + REMEMBER_SECONDS),
        )


def is_trusted_session(token: str) -> bool:
    with session_store() as conn:
        row = conn.execute(
            "SELECT expires_at FROM trusted_sessions WHERE token_hash = ?",
            (session_digest(token),),
        ).fetchone()
        if row is None:
            return False
        if row[0] <= int(time.time()):
            conn.execute(
                "DELETE FROM trusted_sessions WHERE token_hash = ?",
                (session_digest(token),),
            )
            return False
    return True


def forget_session(token: str) -> None:
    with session_store() as conn:
        conn.execute(
            "DELETE FROM trusted_sessions WHERE token_hash = ?",
            (session_digest(token),),
        )


def revoke_all_trusted_sessions() -> int:
    with session_store() as conn:
        count = conn.execute("SELECT COUNT(*) FROM trusted_sessions").fetchone()[0]
        conn.execute("DELETE FROM trusted_sessions")
        return count



def load_or_create_password() -> str:
    """Gera uma credencial local forte na primeira execução."""
    if not ENV_FILE.exists() and not os.getenv("PC_CONTROL_PASSWORD"):
        new_password = secrets.token_urlsafe(24)
        try:
            with ENV_FILE.open("x", encoding="utf-8") as handle:
                handle.write(f"PC_CONTROL_PASSWORD={new_password}\n")
            print("\n[PRIMEIRA EXECUÇÃO] Senha gerada em: .env")
            print("Abra o arquivo .env no Bloco de Notas para ver sua senha.")
            print("NÃO compartilhe nem publique esse arquivo.\n")
        except FileExistsError:
            pass

    load_dotenv(ENV_FILE, override=False)
    password = os.getenv("PC_CONTROL_PASSWORD", "")
    if len(password) < 16:
        raise RuntimeError("Defina PC_CONTROL_PASSWORD com 16+ caracteres no arquivo .env")
    return password


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_audit_logging()
    app.state.password = load_or_create_password()
    with session_store() as conn:
        conn.execute("DELETE FROM trusted_sessions WHERE expires_at <= ?", (int(time.time()),))
    psutil.cpu_percent(interval=None)
    try:
        HISTORY.start()
    except (OSError, sqlite3.DatabaseError):
        LOGGER.exception("Histórico opcional indisponível; demais controles continuam ativos")
    try:
        yield
    finally:
        HISTORY.stop()
        SCHEDULER.stop()
        SESSIONS.clear()


app = FastAPI(
    title="PC Control LAN",
    version="1.1.0-rc1",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "frontend")), name="static")


@app.middleware("http")
async def restrict_to_local_hosts(request: Request, call_next):
    """Mitiga DNS rebinding: o navegador deve acessar IP IPv4 privado/loopback."""
    hostname = request.url.hostname
    if hostname != "localhost":
        try:
            address = ipaddress.ip_address(hostname or "")
            allowed = address.version == 4 and (address.is_private or address.is_loopback)
        except ValueError:
            allowed = False
        if not allowed:
            return JSONResponse(status_code=400, content={"detail": "Use o IPv4 local do PC."})

    # Rejeita requests de outro site sem permitir CORS nem origens externas.
    if request.url.path.startswith("/api/") and request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        origin = request.headers.get("origin")
        expected_origin = f"{request.url.scheme}://{request.headers.get('host', '')}"
        if origin is not None and origin != expected_origin:
            return JSONResponse(status_code=403, content={"detail": "Origem não permitida."})

    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; "
        "img-src 'self' data: blob:; connect-src 'self'; font-src 'self'; "
        "manifest-src 'self'; object-src 'none'; base-uri 'none'; "
        "form-action 'self'; frame-ancestors 'none'"
    )
    return response


class LoginPayload(BaseModel):
    password: str = Field(min_length=1, max_length=256)
    remember_device: bool = False


def require_panel_header(x_pc_panel: str | None = Header(default=None)):
    """Cabeçalho não simples + sem CORS: proteção extra contra CSRF."""
    if x_pc_panel != "1":
        raise HTTPException(status_code=403, detail="Requisição inválida.")


def require_login(
    request: Request,
    session: str | None = Cookie(default=None, alias=COOKIE_NAME),
) -> str:
    if not session:
        raise HTTPException(status_code=401, detail="Faça login para continuar.")
    expiry = SESSIONS.get(session, 0)
    if expiry > time.monotonic():
        return session
    SESSIONS.pop(session, None)
    # Tokens de 30 dias nunca são aceitos por HTTP.
    if request.url.scheme == "https" and is_trusted_session(session):
        return session
    raise HTTPException(status_code=401, detail="Sua sessão expirou.")


@app.get("/", include_in_schema=False)
def homepage():
    # A página principal nunca deve ser cacheada por um proxy ou service worker.
    return FileResponse(BASE_DIR / "frontend" / "index.html", headers={"Cache-Control": "no-store"})


@app.get("/manifest.webmanifest", include_in_schema=False)
def app_manifest():
    return FileResponse(
        BASE_DIR / "frontend" / "manifest.webmanifest",
        media_type="application/manifest+json",
        headers={"Cache-Control": "no-cache"},
    )


@app.get("/sw.js", include_in_schema=False)
def service_worker():
    # O arquivo precisa estar na raiz para controlar o escopo "/" da PWA.
    return FileResponse(
        BASE_DIR / "frontend" / "sw.js",
        media_type="text/javascript",
        headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"},
    )


@app.post("/api/login", dependencies=[Depends(require_panel_header)])
def login(payload: LoginPayload, request: Request, response: Response):
    ip = request.client.host if request.client else "desconhecido"
    now = time.monotonic()
    attempts = [t for t in FAILED_LOGINS.get(ip, []) if now - t < LOGIN_WINDOW_SECONDS]
    FAILED_LOGINS[ip] = attempts
    if len(attempts) >= MAX_FAILED_LOGINS:
        raise HTTPException(status_code=429, detail="Muitas tentativas. Tente novamente em alguns minutos.")

    if not secrets.compare_digest(payload.password, request.app.state.password):
        attempts.append(now)
        raise HTTPException(status_code=401, detail="Senha incorreta.")

    if payload.remember_device and request.url.scheme != "https":
        raise HTTPException(
            status_code=400,
            detail="Para confiar neste dispositivo por 30 dias, ative o HTTPS local.",
        )

    FAILED_LOGINS.pop(ip, None)
    session = secrets.token_urlsafe(32)
    if payload.remember_device:
        store_trusted_session(session)
    else:
        SESSIONS[session] = now + SESSION_SECONDS

    response.set_cookie(
        key=COOKIE_NAME,
        value=session,
        max_age=REMEMBER_SECONDS if payload.remember_device else SESSION_SECONDS,
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https",
        path="/",
    )
    return {"message": "Autenticado", "remembered": payload.remember_device}


@app.post("/api/logout", dependencies=[Depends(require_panel_header)])
def logout(response: Response, session: str = Depends(require_login)):
    SESSIONS.pop(session, None)
    forget_session(session)
    response.delete_cookie(COOKIE_NAME, path="/")
    return {"message": "Sessão encerrada"}


@app.post("/api/trusted-devices/revoke-all", dependencies=[Depends(require_panel_header)])
def revoke_trusted_devices(response: Response, _: str = Depends(require_login)):
    """Revoga todos os dispositivos lembrados e encerra a sessão atual."""
    removed = revoke_all_trusted_sessions()
    SESSIONS.clear()
    response.delete_cookie(COOKIE_NAME, path="/")
    return {"message": "Dispositivos confiáveis desconectados.", "revoked": removed}


@app.get("/api/status")
def status(_: str = Depends(require_login)):
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage(os.getenv("SystemDrive", "C:") + "\\" if os.name == "nt" else "/")
    return {
        "hostname": socket.gethostname(),
        "system": platform.system(),
        "cpu_percent": round(psutil.cpu_percent(interval=None), 1),
        "memory_percent": round(memory.percent, 1),
        "memory_total_gb": round(memory.total / (1024 ** 3), 1),
        "disk_percent": round(disk.percent, 1),
        "uptime_seconds": max(0, int(time.time() - psutil.boot_time())),
    }


@app.get("/api/advanced-status")
def advanced_status(_: str = Depends(require_login)):
    """Métricas e processos em modo leitura, sem PIDs/caminhos/argumentos."""
    return advanced_snapshot()


@app.get("/api/storage")
def storage_status(_: str = Depends(require_login)):
    """Uso resumido de unidades montadas, sem leitura de arquivos."""
    return {"drives": storage_snapshot()}


@app.get("/api/history")
def performance_history(
    hours: int = Query(default=6, ge=1, le=24),
    _: str = Depends(require_login),
):
    """Histórico local por até 24 horas, sem processos, IDs ou caminhos."""
    try:
        return {"hours": hours, "points": HISTORY.history(hours)}
    except (OSError, sqlite3.DatabaseError) as exc:
        raise HTTPException(
            status_code=503, detail="Histórico temporariamente indisponível."
        ) from exc


@app.get("/api/tools/features")
def tool_features(_: str = Depends(require_login)):
    return {"screenshots_enabled": os.getenv(
        "PC_CONTROL_SCREENSHOT_ENABLED", "0"
    ).strip() == "1"}


def require_secure(request: Request) -> None:
    if request.url.scheme != "https":
        raise HTTPException(status_code=403, detail="Esta função exige HTTPS local.")


class ClipboardPayload(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


@app.post("/api/tools/monitor-off", dependencies=[Depends(require_panel_header)])
def turn_monitor_off(request: Request, _: str = Depends(require_login)):
    require_secure(request)
    try:
        monitor_off()
    except DeviceUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    LOGGER.info("Solicitação de desligamento do monitor")
    return {"message": "Comando enviado. O monitor pode reacender com mouse ou teclado."}


@app.post("/api/tools/clipboard", dependencies=[Depends(require_panel_header)])
def set_remote_clipboard(
    payload: ClipboardPayload, request: Request, _: str = Depends(require_login)
):
    require_secure(request)
    try:
        write_clipboard_text(payload.text)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except DeviceUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    LOGGER.info("Área de transferência atualizada (%d caracteres)", len(payload.text))
    return {"message": "Texto copiado para a área de transferência do ECHO."}


@app.post("/api/tools/screenshot", dependencies=[Depends(require_panel_header)])
def screenshot(request: Request, _: str = Depends(require_login)):
    """Uma captura sob demanda; nunca salva disco ou ativa transmissão contínua."""
    require_secure(request)
    try:
        content = capture_desktop_jpeg()
    except DeviceUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    LOGGER.info("Captura sob demanda realizada")
    return Response(
        content=content, media_type="image/jpeg",
        headers={"Cache-Control": "no-store, private", "Content-Disposition": "inline"},
    )


@app.post("/api/media/{action}", dependencies=[Depends(require_panel_header)])
def take_media_action(action: str, request: Request, _: str = Depends(require_login)):
    if request.url.scheme != "https":
        raise HTTPException(status_code=403, detail="Controle de mídia exige HTTPS local.")
    if action not in MEDIA_KEYS:
        raise HTTPException(status_code=404, detail="Comando de mídia não permitido.")
    try:
        media_command(action)
    except MediaUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    LOGGER.info("Comando de mídia: %s", action)
    return {"message": "Comando de mídia enviado. O aplicativo ativo pode ou não responder."}


@app.get("/api/apps")
def available_apps(_: str = Depends(require_login)):
    """Somente IDs e nomes permitidos. Nunca entrega caminhos de arquivos."""
    return {"apps": list_approved_apps()}


@app.post("/api/apps/{app_id}/launch", dependencies=[Depends(require_panel_header)])
def launch_app(app_id: str, request: Request, _: str = Depends(require_login)):
    """Sem shell, comandos, argumentos ou caminho fornecido pelo iPhone."""
    if request.url.scheme != "https":
        raise HTTPException(status_code=403, detail="Abrir aplicativos exige HTTPS local.")
    if app_id not in APPROVED_APPS:
        raise HTTPException(status_code=404, detail="Aplicativo não autorizado.")
    try:
        name = launch_approved_app(app_id)
    except LaunchRateLimited as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except ApplicationUnavailable as exc:
        LOGGER.warning("Abertura de aplicativo falhou para ID %s: %s", app_id, exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    LOGGER.info("Solicitação de abertura: %s", app_id)
    return {"message": f"Solicitação para abrir {name} enviada ao ECHO."}


@app.post("/api/apps/{app_id}/close", dependencies=[Depends(require_panel_header)])
def close_app(app_id: str, request: Request, _: str = Depends(require_login)):
    """Solicita fechamento normal de janelas de aplicativos permitidos."""
    if request.url.scheme != "https":
        raise HTTPException(status_code=403, detail="Fechar aplicativos exige HTTPS local.")
    if app_id not in APPROVED_APPS:
        raise HTTPException(status_code=404, detail="Aplicativo não autorizado.")
    try:
        name, count = close_approved_app(app_id)
    except LaunchRateLimited as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except ApplicationUnavailable as exc:
        LOGGER.warning("Fechamento de aplicativo falhou para ID %s: %s", app_id, exc)
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    LOGGER.info("Solicitação de fechamento: %s (%d janelas)", app_id, count)
    return {
        "message": (
            f"Fechamento solicitado para {name} ({count} janela(s)). "
            "O programa pode pedir confirmação para salvar o trabalho."
        ),
        "windows_notified": count,
    }


@app.get("/api/volume")
def volume_status(_: str = Depends(require_login)):
    """Lê apenas o dispositivo de saída padrão; nunca modifica aplicações."""
    try:
        return get_volume_state()
    except AudioUnavailable as exc:
        LOGGER.warning("Áudio indisponível: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/volume/{action}", dependencies=[Depends(require_panel_header)])
def volume_action(action: str, _: str = Depends(require_login)):
    if action not in {"up", "down", "toggle-mute"}:
        raise HTTPException(status_code=404, detail="Ação de áudio não permitida.")
    try:
        return change_volume(action)
    except AudioUnavailable as exc:
        LOGGER.warning("Áudio indisponível: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc


def issue_windows_suspend() -> None:
    """Espera a API responder antes de suspender o computador."""
    try:
        suspend_windows()
    except Exception:
        LOGGER.exception("O Windows não conseguiu entrar em suspensão")


def issue_windows_shutdown(action: str) -> None:
    """Executa após responder à API, sem /f nem timeout positivo."""
    command = ["shutdown", "/r" if action == "restart" else "/s", "/t", "0"]
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            check=False,
        )
        if result.returncode:
            LOGGER.error("Falha no shutdown (%s): %s", result.returncode, result.stderr.strip())
    except Exception:
        LOGGER.exception("Falha ao executar o comando do Windows")


def _execute_scheduled(action: str, apps: list[str]) -> None:
    """Somente ações aprovadas, executadas no processo do servidor."""
    LOGGER.info("Agendamento acionado: %s; %d aplicativos", action, len(apps))
    if action == "shutdown":
        issue_windows_shutdown("shutdown")
    elif action == "suspend":
        issue_windows_suspend()
    elif action == "routine":
        for app_id in apps:
            if app_id not in APPROVED_APPS:
                continue
            try:
                launch_approved_app(app_id)
            except (ApplicationUnavailable, LaunchRateLimited):
                LOGGER.warning("Rotina programada: aplicativo indisponível: %s", app_id)


SCHEDULER = TimedActions(_execute_scheduled)


class SchedulePayload(BaseModel):
    when: str = Field(min_length=16, max_length=24)
    action: str
    apps: list[str] = Field(default_factory=list, max_length=4)


@app.get("/api/schedule")
def scheduled_status(_: str = Depends(require_login)):
    return SCHEDULER.status()


@app.post("/api/schedule", dependencies=[Depends(require_panel_header)])
def create_schedule(
    payload: SchedulePayload, request: Request, _: str = Depends(require_login)
):
    require_secure(request)
    if payload.action == "routine":
        if not payload.apps or len(set(payload.apps)) != len(payload.apps):
            raise HTTPException(status_code=422, detail="Selecione até 4 aplicativos distintos.")
        if any(app_id not in APPROVED_APPS for app_id in payload.apps):
            raise HTTPException(status_code=422, detail="Aplicativo não autorizado.")
    elif payload.action not in {"suspend", "shutdown"} or payload.apps:
        raise HTTPException(status_code=422, detail="Agendamento não permitido.")
    try:
        result = SCHEDULER.create(payload.when, payload.action, payload.apps)
    except ScheduleError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    LOGGER.info("Agendamento criado: %s", payload.action)
    return result


@app.delete("/api/schedule", dependencies=[Depends(require_panel_header)])
def cancel_schedule(request: Request, _: str = Depends(require_login)):
    require_secure(request)
    if not SCHEDULER.cancel():
        raise HTTPException(status_code=409, detail="Nenhum agendamento ativo.")
    LOGGER.info("Agendamento cancelado")
    return {"message": "Agendamento cancelado.", "active": False}


@app.post("/api/actions/{action}", dependencies=[Depends(require_panel_header)])
def take_action(action: str, _: str = Depends(require_login)):
    if action not in {"lock", "restart", "shutdown", "suspend"}:
        raise HTTPException(status_code=404, detail="Ação não permitida.")
    if sys.platform != "win32":
        raise HTTPException(status_code=501, detail="Este MVP executa ações apenas no Windows.")

    if action == "lock":
        LOGGER.info("Ação local solicitada: lock")
        if not ctypes.windll.user32.LockWorkStation():
            raise HTTPException(status_code=500, detail="Não foi possível bloquear a sessão.")
        return {"message": "Sessão bloqueada."}

    if action == "suspend":
        LOGGER.info("Ação local solicitada: suspend")
        timer = threading.Timer(1.5, issue_windows_suspend)
        timer.daemon = True
        timer.start()
        return {"message": "Suspensão solicitada. O ECHO poderá ser acordado via Wake-on-LAN."}

    LOGGER.info("Ação local solicitada: %s", action)
    timer = threading.Timer(1.5, issue_windows_shutdown, args=(action,))
    timer.daemon = True
    timer.start()
    return {"message": "Comando enviado. Salve seu trabalho antes de usar essa função."}


if __name__ == "__main__":
    # A configuracao TLS precisa ser carregada antes do Uvicorn iniciar.
    load_dotenv(ENV_FILE, override=False)
    cert_setting = os.getenv("PC_CONTROL_TLS_CERT", "").strip()
    key_setting = os.getenv("PC_CONTROL_TLS_KEY", "").strip()
    if bool(cert_setting) != bool(key_setting):
        raise RuntimeError("Configure PC_CONTROL_TLS_CERT e PC_CONTROL_TLS_KEY juntos.")

    uvicorn_options: dict = {}
    scheme = "http"
    if cert_setting and key_setting:
        cert_path = Path(cert_setting)
        key_path = Path(key_setting)
        if not cert_path.is_absolute():
            cert_path = BASE_DIR / cert_path
        if not key_path.is_absolute():
            key_path = BASE_DIR / key_path
        if not cert_path.is_file() or not key_path.is_file():
            raise RuntimeError("Certificado HTTPS não encontrado. Confira as configurações do .env.")
        uvicorn_options = {"ssl_certfile": str(cert_path), "ssl_keyfile": str(key_path)}
        scheme = "https"

    print("\nPC Control LAN")
    print(f"Abra no PC: {scheme}://127.0.0.1:{PORT}")
    print(f"No iPhone: {scheme}://IPV4-DO-PC:{PORT}")
    if scheme == "https":
        print("Conexão TLS ativada. Dispositivos confiáveis disponíveis por 30 dias.")
    else:
        print("HTTP local: login de 8 horas, sem opção de dispositivo confiável.")
    print("Permita acesso somente em redes privadas no Firewall do Windows.\n")
    uvicorn.run(app, host="0.0.0.0", port=PORT, access_log=False, **uvicorn_options)
