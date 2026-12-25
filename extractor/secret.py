"""Keeps API keys unreadable on disk. Windows locks them to your Windows login, so a copied settings file is no use."""

import base64
import sys

LOCKED, OPEN = "locked:", "open:"


def _windows(data: bytes, lock: bool) -> bytes:
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]
    given, got = Blob(len(data), ctypes.create_string_buffer(data, len(data))), Blob()
    crypt = ctypes.windll.crypt32
    work = crypt.CryptProtectData if lock else crypt.CryptUnprotectData
    if not work(ctypes.byref(given), None, None, None, None, 1, ctypes.byref(got)):      # 1: never show a window
        raise OSError("Windows wouldn't lock or unlock the key")
    try:
        return ctypes.string_at(got.data, got.size)
    finally:
        ctypes.windll.kernel32.LocalFree(got.data)


def lock(text: str) -> str:
    if sys.platform != "win32":
        return OPEN + text
    return LOCKED + base64.b64encode(_windows(text.encode(), True)).decode()


def unlock(saved: str) -> str:
    """The key, or nothing if it was locked by another Windows login."""
    if saved.startswith(OPEN):
        return saved[len(OPEN):]
    try:
        return _windows(base64.b64decode(saved[len(LOCKED):]), False).decode()
    except (OSError, ValueError, AttributeError):
        return ""
