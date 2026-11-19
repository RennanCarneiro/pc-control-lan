"""Ferramentas opcionais do ECHO: monitor, clipboard e captura sob demanda.

Somente a API autenticada decide quando chamá-las. Nunca executa comandos
recebidos do navegador; a captura não faz streaming nem grava no disco.
"""
from __future__ import annotations

import ctypes
import io
import os
import sys
import threading
import time
from ctypes import wintypes


class DeviceUnavailable(RuntimeError):
    """A operação não pôde ser realizada no desktop interativo."""


_SCREEN_LOCK = threading.Lock()
_LAST_CAPTURE = 0.0
_CAPTURE_INTERVAL = 15.0


def monitor_off() -> None:
    """Solicita desligar os monitores via WM_SYSCOMMAND/SC_MONITORPOWER.

    Não suspende Windows e não interrompe programas. Movimento do mouse ou
    entrada de teclado pode reacender a tela.
    """
    if sys.platform != "win32":
        raise DeviceUnavailable("Controle do monitor disponível apenas no Windows.")
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    func = user32.SendMessageTimeoutW
    func.argtypes = (
        wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
        wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t),
    )
    func.restype = ctypes.c_void_p
    result = ctypes.c_size_t()
    # HWND_BROADCAST = 0xFFFF; SC_MONITORPOWER = 0xF170; 2 = off
    if not func(0xFFFF, 0x0112, 0xF170, 2, 0x0002, 500, ctypes.byref(result)):
        raise DeviceUnavailable("O Windows não aceitou o comando de desligar a tela.")


def write_clipboard_text(text: str) -> None:
    """Escreve texto UTF-16 na área de transferência da sessão Windows.

    Sem automação de colagem, teclas, shell ou execução de URLs.
    """
    if sys.platform != "win32":
        raise DeviceUnavailable("Área de transferência disponível apenas no Windows.")
    if not isinstance(text, str) or not text.strip() or len(text) > 4000 or "\x00" in text:
        raise ValueError("Envie um texto de até 4.000 caracteres, sem caracteres nulos.")

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32.OpenClipboard.argtypes = (wintypes.HWND,)
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.EmptyClipboard.argtypes = ()
    user32.EmptyClipboard.restype = wintypes.BOOL
    user32.SetClipboardData.argtypes = (wintypes.UINT, ctypes.c_void_p)
    user32.SetClipboardData.restype = ctypes.c_void_p
    user32.CloseClipboard.argtypes = ()
    user32.CloseClipboard.restype = wintypes.BOOL
    kernel32.GlobalAlloc.argtypes = (wintypes.UINT, ctypes.c_size_t)
    kernel32.GlobalAlloc.restype = ctypes.c_void_p
    kernel32.GlobalLock.argtypes = (ctypes.c_void_p,)
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = (ctypes.c_void_p,)
    kernel32.GlobalUnlock.restype = wintypes.BOOL
    kernel32.GlobalFree.argtypes = (ctypes.c_void_p,)
    kernel32.GlobalFree.restype = ctypes.c_void_p

    content = text.encode("utf-16-le") + b"\x00\x00"
    clipboard_open = False
    handle = None
    try:
        if not user32.OpenClipboard(None):
            raise DeviceUnavailable("A área de transferência está ocupada. Tente novamente.")
        clipboard_open = True
        handle = kernel32.GlobalAlloc(0x0002, len(content))  # GMEM_MOVEABLE
        if not handle:
            raise DeviceUnavailable("Não foi possível reservar memória para o texto.")
        pointer = kernel32.GlobalLock(handle)
        if not pointer:
            raise DeviceUnavailable("Não foi possível preparar o texto.")
        try:
            ctypes.memmove(pointer, content, len(content))
        finally:
            kernel32.GlobalUnlock(handle)
        if not user32.EmptyClipboard():
            raise DeviceUnavailable("Não foi possível limpar a área de transferência.")
        if not user32.SetClipboardData(13, handle):  # CF_UNICODETEXT
            raise DeviceUnavailable("O Windows recusou o conteúdo.")
        handle = None  # ownership transferido ao Windows
    finally:
        if handle:
            kernel32.GlobalFree(handle)
        if clipboard_open:
            user32.CloseClipboard()


def capture_desktop_jpeg() -> bytes:
    """Uma captura redimensionada, sob demanda e desabilitada por padrão.

    Nunca salva arquivos nem acessa câmeras. Requer conta Windows interativa.
    """
    global _LAST_CAPTURE
    if sys.platform != "win32":
        raise DeviceUnavailable("Capturas disponíveis apenas no Windows.")
    if os.getenv("PC_CONTROL_SCREENSHOT_ENABLED", "0").strip() != "1":
        raise DeviceUnavailable(
            "Capturas desativadas. Habilite PC_CONTROL_SCREENSHOT_ENABLED=1 no .env."
        )
    with _SCREEN_LOCK:
        now = time.monotonic()
        if now - _LAST_CAPTURE < _CAPTURE_INTERVAL:
            raise DeviceUnavailable("Aguarde 15 segundos antes de outra captura.")
        try:
            from PIL import ImageGrab
        except (ImportError, OSError) as exc:
            raise DeviceUnavailable(
                "Instale Pillow no ambiente virtual para usar capturas."
            ) from exc
        try:
            image = ImageGrab.grab(all_screens=False)
            image = image.convert("RGB")
            image.thumbnail((1280, 900))
            output = io.BytesIO()
            image.save(output, format="JPEG", quality=68, optimize=True)
            data = output.getvalue()
        except (OSError, ValueError, RuntimeError) as exc:
            raise DeviceUnavailable(
                "Não foi possível capturar a sessão interativa do Windows."
            ) from exc
        if len(data) > 2 * 1024 * 1024:
            raise DeviceUnavailable("Captura excedeu o tamanho permitido.")
        _LAST_CAPTURE = now
        return data
