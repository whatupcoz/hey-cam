import ctypes
from ctypes import wintypes

from PySide6.QtCore import (
    QAbstractNativeEventFilter,
    QCoreApplication,
    QObject,
    Qt,
    Signal,
)

WM_HOTKEY = 0x0312
MOD_NOREPEAT = 0x4000  # no repetir mientras la tecla se mantiene pulsada
VK_F8 = 0x77
HOTKEY_ID = 1


class _HotkeyFilter(QAbstractNativeEventFilter):
    """Recibe los mensajes de Windows y avisa cuando llega WM_HOTKEY."""

    def __init__(self, callback):
        super().__init__()
        self._callback = callback

    def nativeEventFilter(self, event_type, message):
        if bytes(event_type) in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                self._callback()
        return False, 0


class GlobalHotkey(QObject):
    """Atajo de teclado que funciona aunque Hey Cam no tenga el foco."""

    pressed = Signal()

    def __init__(self, virtual_key=VK_F8):
        super().__init__()
        self._virtual_key = virtual_key
        self._filter = None
        self.registered = False

    def register(self):
        """Devuelve True si Windows aceptó el atajo, False si no."""
        if self.registered:
            return True
        if not hasattr(ctypes, "windll"):
            return False  # no es Windows

        user32 = ctypes.windll.user32
        user32.RegisterHotKey.argtypes = [
            wintypes.HWND,
            ctypes.c_int,
            wintypes.UINT,
            wintypes.UINT,
        ]
        user32.RegisterHotKey.restype = wintypes.BOOL

        # HWND = None: el atajo pertenece al programa y no a una ventana.
        # Así sigue vivo aunque la ventana se recree (botón 📌).
        if not user32.RegisterHotKey(None, HOTKEY_ID, MOD_NOREPEAT, self._virtual_key):
            return False  # otra aplicación ya usa esa tecla

        self._filter = _HotkeyFilter(self._emit_pressed)
        QCoreApplication.instance().installNativeEventFilter(self._filter)
        self.registered = True
        return True

    def unregister(self):
        if not self.registered:
            return
        ctypes.windll.user32.UnregisterHotKey(None, HOTKEY_ID)
        QCoreApplication.instance().removeNativeEventFilter(self._filter)
        self._filter = None
        self.registered = False

    def _emit_pressed(self):
        # Salir rápido del filtro de eventos: la señal se atiende después
        self.pressed.emit()