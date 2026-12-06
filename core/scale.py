"""Escala de lo que ven los estudiantes según el tamaño de la pantalla del aula
(sin Qt, para poder probarlo).

La interfaz se diseñó para una pantalla de 1920x1080 (escala 1.0). En una
pantalla más pequeña (por ejemplo un televisor que Windows muestra a 1366x768) todo
se dibuja más chico, y en una más grande, más grande, para que siga viéndose
igual de bien y no se solape. Las medidas son las "lógicas" de Windows: con la
escala de pantalla de Windows al 150 %, una pantalla de 1920x1080 cuenta
como 1280x720.
"""

REFERENCE_WIDTH = 1920
REFERENCE_HEIGHT = 1080
MIN_SCALE = 0.5
MAX_SCALE = 1.5
STEP = 0.05   # se redondea a pasos de 0.05: así 0.99 es exactamente 1.0


def ui_scale(width, height):
    """Escala (0.5 a 1.5) para una pantalla de `width` x `height` píxeles.

    Se usa la dimensión más ajustada, así una pantalla angosta (4:3) o muy
    ancha (21:9) no se pasa de grande. Una pantalla de 1920x1080 da 1.0.
    """
    if width <= 0 or height <= 0:
        return 1.0
    raw = min(width / REFERENCE_WIDTH, height / REFERENCE_HEIGHT)
    raw = max(MIN_SCALE, min(MAX_SCALE, raw))
    return round(round(raw / STEP) * STEP, 2)
