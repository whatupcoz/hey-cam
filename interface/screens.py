from PySide6.QtGui import QGuiApplication

from core.scale import ui_scale

_classroom_name = ""


def set_classroom_screen(name):
    """Recuerda cuál es la pantalla del aula, la que ven los estudiantes."""
    global _classroom_name
    _classroom_name = name or ""


def classroom_screen():
    """La pantalla del aula. Si no se eligió una, o ya no está conectada,
    se usa la principal."""
    if _classroom_name:
        for screen in QGuiApplication.screens():
            if screen.name() == _classroom_name:
                return screen
    return QGuiApplication.primaryScreen()


def classroom_scale():
    """Escala de lo que ven los estudiantes según la pantalla del aula
    (1.0 = 1920x1080; ver core/scale.py)."""
    size = classroom_screen().geometry()
    return ui_scale(size.width(), size.height())


def classroom_area():
    """El área útil de la pantalla del aula como (izquierda, arriba, ancho,
    alto), para las cuentas de posición de core/placement.py."""
    area = classroom_screen().availableGeometry()
    return (area.x(), area.y(), area.width(), area.height())


def private_screen():
    """Una pantalla distinta a la del aula, si hay otra: para los diálogos que
    los estudiantes no deben ver. Con una sola pantalla devuelve esa misma."""
    classroom = classroom_screen()
    for screen in QGuiApplication.screens():
        if screen.name() != classroom.name():
            return screen
    return classroom


def has_private_screen():
    return private_screen().name() != classroom_screen().name()
