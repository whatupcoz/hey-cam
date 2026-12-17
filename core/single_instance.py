"""Impide abrir Hey Cam dos veces a la vez.

Usa un "mutex" con nombre de Windows: el sistema lo libera solo cuando el
programa termina, aunque se cierre de golpe, así que nunca queda bloqueado.
"""
import sys

NAME = "Local\\HeyCam-single-instance"
ERROR_ALREADY_EXISTS = 183

_handle = None  # se guarda para que el mutex viva mientras corre la app


def _windows_kernel():
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.argtypes = [
        ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR,
    ]
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    return kernel32, ctypes.get_last_error


def acquire(kernel=None, platform=None):
    """True si esta es la única copia abierta; False si ya hay otra.

    Ante cualquier duda devuelve True: es preferible abrir la app a dejar al
    profesor sin ella por un fallo de este control.
    """
    global _handle
    if (platform or sys.platform) != "win32":
        return True
    try:
        kernel32, last_error = kernel or _windows_kernel()
        handle = kernel32.CreateMutexW(None, False, NAME)
        error = last_error()
    except Exception:
        return True
    if not handle:
        return True
    if error == ERROR_ALREADY_EXISTS:
        kernel32.CloseHandle(handle)
        return False
    _handle = handle
    return True
