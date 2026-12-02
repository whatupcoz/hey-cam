"""Logica de la barra de pildoras (sin Qt, se prueba con unittest).

La pildora del temporizador es pequena mientras no hay tiempo puesto y
se agranda cuando el profesor lo fija (a mano o con la voz). Al terminar
el tiempo se queda grande unos segundos y vuelve a su tamano. Las demas
pildoras se corren a la derecha para dejarle sitio y regresan despues.

Aqui solo hay numeros: cuando es grande, cuanto mide cada cosa y donde
queda cada pildora. Dibujar es trabajo de interface/.
"""

from collections import namedtuple

from modules.timer.timer_logic import CountdownTimer

SMALL = "small"
LARGE = "large"

FINISH_HOLD_SECONDS = 5.0     # tras llegar a cero, sigue grande este tiempo
TRANSITION_SECONDS = 0.35     # lo que tarda en agrandarse o encogerse

PILL_HEIGHT = 48
TIMER_SMALL = (132, 48)       # (ancho, alto) sin tiempo puesto
TIMER_LARGE = (300, 96)       # con tiempo puesto
GAP = 10
MARGIN = 8

Rect = namedtuple("Rect", "x y w h")


class TimerPillMode:
    """Decide si la pildora del temporizador va pequena o grande.

    Se agranda con `arm()` (el profesor fijo un tiempo) o sola cuando
    el temporizador corre o esta en pausa. Vuelve a pequena con
    `disarm()` (reiniciar) o `hold` segundos despues de terminar.
    """

    def __init__(self, hold=FINISH_HOLD_SECONDS):
        self._hold = float(hold)
        self._armed = False
        self._finished_at = None

    def arm(self):
        self._armed = True

    def disarm(self):
        self._armed = False

    def update(self, state, now):
        """Devuelve SMALL o LARGE. `state` es el del CountdownTimer."""
        if state in (CountdownTimer.RUNNING, CountdownTimer.PAUSED):
            self._armed = True
            self._finished_at = None
        elif state == CountdownTimer.FINISHED:
            if self._finished_at is None:
                self._finished_at = now
            if now - self._finished_at >= self._hold:
                self._armed = False
        else:  # IDLE
            self._finished_at = None
        return LARGE if self._armed else SMALL


def ease(progress):
    """Arranque y llegada suaves (0 a 1)."""
    p = max(0.0, min(1.0, progress))
    return p * p * (3 - 2 * p)


def advance(progress, mode, dt, duration=TRANSITION_SECONDS):
    """Mueve `progress` (0 = pequena, 1 = grande) hacia el modo pedido."""
    target = 1.0 if mode == LARGE else 0.0
    step = max(0.0, dt) / duration
    if progress < target:
        return min(target, progress + step)
    return max(target, progress - step)


def _lerp(a, b, t):
    return a + (b - a) * t


def compute_layout(progress, other_widths):
    """Donde queda cada pildora.

    `progress`: 0 (temporizador pequeno) a 1 (grande).
    `other_widths`: anchos de las demas pildoras, de izquierda a derecha.
    Devuelve (rect del temporizador, [rect de cada otra], (ancho, alto)
    de toda la barra). El borde de arriba del temporizador nunca se mueve
    (la barra va pegada a la esquina); al agrandarse crece hacia abajo y
    las demas pildoras se centran respecto a el.
    """
    t = ease(progress)
    timer_w = round(_lerp(TIMER_SMALL[0], TIMER_LARGE[0], t))
    timer_h = round(_lerp(TIMER_SMALL[1], TIMER_LARGE[1], t))
    bar_h = TIMER_LARGE[1] + 2 * MARGIN

    timer = Rect(MARGIN, MARGIN, timer_w, timer_h)

    others = []
    x = MARGIN + timer_w + GAP
    other_y = MARGIN + (timer_h - PILL_HEIGHT) // 2
    for width in other_widths:
        others.append(Rect(x, other_y, width, PILL_HEIGHT))
        x += width + GAP
    bar_w = x - GAP + MARGIN if others else MARGIN + timer_w + MARGIN
    return timer, others, (bar_w, bar_h)