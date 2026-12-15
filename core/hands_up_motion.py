"""Movimiento de los personajes de Hands Up (sin Qt, para poder probarlo).

El widget solo pregunta "como se ve un personaje que lleva X ms apareciendo"
y dibuja lo que se le responde.
"""

import math

APPEAR_MS = 420        # un personaje nuevo "salta" a su sitio
LEAVE_MS = 260         # el atendido se va
SETTLE_SPEED = 14.0    # que tan rapido los demas se acomodan (mas = mas rapido)
OVERSHOOT = 1.9        # cuanto rebota al aparecer


def clamp01(value):
    return max(0.0, min(1.0, value))


def ease_out_back(t, overshoot=OVERSHOOT):
    """Sube pasandose un poquito de 1 y vuelve: da el efecto de rebote."""
    t = clamp01(t) - 1.0
    return 1.0 + (overshoot + 1.0) * t ** 3 + overshoot * t ** 2


def appear(elapsed_ms):
    """(escala, opacidad) de un personaje que lleva 'elapsed_ms' apareciendo."""
    t = clamp01(elapsed_ms / APPEAR_MS)
    scale = 0.35 + 0.65 * ease_out_back(t)
    opacity = clamp01(t * 2.2)
    return max(0.0, scale), opacity


def leave(elapsed_ms):
    """(escala, opacidad, desplazamiento hacia abajo de 0 a 1) al irse."""
    t = clamp01(elapsed_ms / LEAVE_MS)
    eased = t * t
    return 1.0 - 0.25 * eased, 1.0 - t, eased


def is_finished(elapsed_ms, duration_ms):
    return elapsed_ms >= duration_ms


def approach(current, target, dt_seconds, speed=SETTLE_SPEED):
    """Mueve 'current' hacia 'target' suavemente; llega y se queda."""
    if abs(target - current) < 0.5:
        return target
    return current + (target - current) * (1.0 - math.exp(-speed * max(0.0, dt_seconds)))
