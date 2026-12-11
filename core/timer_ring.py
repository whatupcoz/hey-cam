"""El anillo del Timer: cuanto del arco se ve segun el tiempo que falta.

Qt-free. El arco abarca 270 grados, abierto por abajo, y se vacia hacia la
izquierda (en el sentido de las agujas del reloj, desde abajo a la izquierda).
Los angulos son los de Qt: 0 grados = las 3 en punto, positivo = hacia arriba,
y las unidades son 1/16 de grado.
"""

SWEEP_DEGREES = 270.0
START_DEGREES = 225.0   # abajo a la izquierda


def ring_fraction(remaining, duration):
    """La parte del arco que se ve (de 0.0 a 1.0)."""
    try:
        if duration <= 0:
            return 0.0
        return max(0.0, min(1.0, float(remaining) / float(duration)))
    except (TypeError, ValueError):
        return 0.0


def track_arc():
    """(inicio, extension) del arco completo, en 1/16 de grado. La extension es
    negativa: el arco se dibuja en el sentido de las agujas del reloj."""
    return int(START_DEGREES * 16), -int(SWEEP_DEGREES * 16)


def progress_arc(fraction):
    """(inicio, extension) de la parte que falta por contar."""
    fraction = max(0.0, min(1.0, fraction))
    return int(START_DEGREES * 16), -int(round(SWEEP_DEGREES * 16 * fraction))
