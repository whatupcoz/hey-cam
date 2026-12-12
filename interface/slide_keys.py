"""Presionar teclas en la presentacion de PowerPoint (como un clicker).

Solo para Windows. Antes de cada tecla se revisa que ventana esta al frente
y se aplica la regla de core.slide_control.plan_key: si no es la
presentacion en curso, no se presiona nada.
"""

import ctypes
import sys

from core.slide_control import LABELS, plan_key

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002


def foreground_class():
    """Nombre de clase de la ventana al frente, o None."""
    if sys.platform != "win32":
        return None
    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None
    name = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, name, 256)
    return name.value


def press(action):
    """Presiona la tecla de esa orden si es seguro. Devuelve (enviada, texto)."""
    key, problem = plan_key(action, foreground_class())
    if problem:
        return False, problem
    vk, extended = key
    flags = KEYEVENTF_EXTENDEDKEY if extended else 0
    user32 = ctypes.windll.user32
    user32.keybd_event(vk, 0, flags, 0)
    user32.keybd_event(vk, 0, flags | KEYEVENTF_KEYUP, 0)
    return True, f"Slides: {LABELS[action]}"