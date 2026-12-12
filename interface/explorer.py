"""Abrir una carpeta en el Explorador de Windows con VARIOS archivos ya
seleccionados (para arrastrarlos de una vez a un correo).

`explorer /select,` solo selecciona un archivo; por eso se usa la funcion de
Windows SHOpenFolderAndSelectItems. Esa funcion necesita COM inicializado:
dentro de Hey Cam Qt ya lo hace; si no, se inicializa aqui. Si algo falla
(otro sistema, archivos en carpetas distintas...), se abre con un solo
archivo seleccionado, como antes.
"""

import ctypes
import logging
import subprocess
import sys
from ctypes import wintypes
from pathlib import Path

log = logging.getLogger(__name__)

S_OK = 0
S_FALSE = 1   # COM ya estaba inicializado en este hilo (tambien sirve)


def _select_many(paths):
    """True si Windows abrio la carpeta con todos los archivos seleccionados."""
    shell32 = ctypes.windll.shell32
    ole32 = ctypes.windll.ole32
    shell32.ILCreateFromPathW.restype = ctypes.c_void_p
    shell32.ILCreateFromPathW.argtypes = [wintypes.LPCWSTR]
    shell32.ILFindLastID.restype = ctypes.c_void_p
    shell32.ILFindLastID.argtypes = [ctypes.c_void_p]
    shell32.ILFree.restype = None
    shell32.ILFree.argtypes = [ctypes.c_void_p]
    shell32.SHOpenFolderAndSelectItems.restype = ctypes.c_long
    shell32.SHOpenFolderAndSelectItems.argtypes = [
        ctypes.c_void_p, wintypes.UINT, ctypes.POINTER(ctypes.c_void_p), wintypes.DWORD,
    ]
    ole32.CoInitialize.restype = ctypes.c_long
    ole32.CoInitialize.argtypes = [ctypes.c_void_p]

    started = ole32.CoInitialize(None)
    folder = shell32.ILCreateFromPathW(str(paths[0].parent))
    items = [shell32.ILCreateFromPathW(str(p)) for p in paths]
    try:
        if not folder or not all(items):
            log.warning("No se pudo leer la ruta de algun archivo")
            return False
        # Cada archivo, relativo a la carpeta (la ultima parte de su ruta)
        children = [shell32.ILFindLastID(item) for item in items]
        array = (ctypes.c_void_p * len(children))(*children)
        result = shell32.SHOpenFolderAndSelectItems(folder, len(children), array, 0)
        if result != S_OK:
            log.warning("SHOpenFolderAndSelectItems devolvio %s", hex(result & 0xFFFFFFFF))
        return result == S_OK
    finally:
        for pidl in [folder] + items:
            if pidl:
                shell32.ILFree(pidl)
        if started in (S_OK, S_FALSE):
            ole32.CoUninitialize()   # solo si este codigo lo inicializo


def show_files(paths):
    """Abre la carpeta de los archivos y los deja seleccionados.

    Todos deben estar en la misma carpeta. Si no se puede seleccionar varios,
    selecciona el primero (o abre la carpeta).
    """
    paths = [Path(p) for p in paths if p is not None and Path(p).exists()]
    if not paths:
        return
    if sys.platform == "win32":
        same_folder = all(p.parent == paths[0].parent for p in paths)
        if same_folder and len(paths) > 1:
            try:
                if _select_many(paths):
                    return
            except Exception:
                log.exception("No se pudieron seleccionar varios archivos")
        try:
            subprocess.Popen(["explorer", "/select,", str(paths[0])])
            return
        except OSError:
            log.exception("No se pudo abrir el explorador")