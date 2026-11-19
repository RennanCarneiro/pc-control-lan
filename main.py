"""PC Control LAN: painel local para gerenciar um desktop Windows.

Execute com: python main.py
NUNCA publique esta API diretamente na internet.
"""

from __future__ import annotations

import ctypes
import ipaddress
import logging
import os
import platform
import secrets
import socket
import subprocess
import sys
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

import psutil
import uvicorn
from dotenv import load_dotenv
from fastapi import Cookie, Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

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
    app.state.password = load_or_create_password()
    psutil.cpu_percent(interval=None)
    yield
    SESSIONS.clear()


app = FastAPI(
    title="PC Control LAN",
    version="0.1.0",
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

    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


class LoginPayload(BaseModel):
    password: str = Field(min_length=1, max_length=256)


def require_panel_header(x_pc_panel: str | None = Header(default=None)):
    """Cabeçalho não simples + sem CORS: proteção extra contra CSRF."""
    if x_pc_panel != "1":
        raise HTTPException(status_code=403, detail="Requisição inválida.")


def require_login(session: str | None = Cookie(default=None, alias=COOKIE_NAME)) -> str:
    if not session:
        raise HTTPException(status_code=401, detail="Faça login para continuar.")
    expiry = SESSIONS.get(session, 0)
    if expiry <= time.monotonic():
        SESSIONS.pop(session, None)
        raise HTTPException(status_code=401, detail="Sua sessão expirou.")
    return session


@app.get("/", include_in_schema=False)
def homepage():
    return FileResponse(BASE_DIR / "frontend" / "index.html")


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

    FAILED_LOGINS.pop(ip, None)
    session = secrets.token_urlsafe(32)
    SESSIONS[session] = now + SESSION_SECONDS
    response.set_cookie(
        key=COOKIE_NAME,
        value=session,
        max_age=SESSION_SECONDS,
        httponly=True,
        samesite="strict",
        secure=False,
        path="/",
    )
    return {"message": "Autenticado"}


@app.post("/api/logout", dependencies=[Depends(require_panel_header)])
def logout(response: Response, session: str = Depends(require_login)):
    SESSIONS.pop(session, None)
    response.delete_cookie(COOKIE_NAME, path="/")
    return {"message": "Sessão encerrada"}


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


@app.post("/api/actions/{action}", dependencies=[Depends(require_panel_header)])
def take_action(action: str, _: str = Depends(require_login)):
    if action not in {"lock", "restart", "shutdown"}:
        raise HTTPException(status_code=404, detail="Ação não permitida.")
    if sys.platform != "win32":
        raise HTTPException(status_code=501, detail="Este MVP executa ações apenas no Windows.")

    if action == "lock":
        if not ctypes.windll.user32.LockWorkStation():
            raise HTTPException(status_code=500, detail="Não foi possível bloquear a sessão.")
        return {"message": "Sessão bloqueada."}

    timer = threading.Timer(1.5, issue_windows_shutdown, args=(action,))
    timer.daemon = True
    timer.start()
    return {"message": "Comando enviado. Salve seu trabalho antes de usar essa função."}


if __name__ == "__main__":
    print("\nPC Control LAN")
    print(f"Abra no PC: http://127.0.0.1:{PORT}")
    print("No iPhone, use http://IPV4-DO-PC:8765 (descubra com ipconfig)")
    print("Permita acesso somente em redes privadas no Firewall do Windows.\n")
    uvicorn.run(app, host="0.0.0.0", port=PORT, access_log=False)
