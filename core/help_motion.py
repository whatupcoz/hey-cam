"""Cómo entra, se queda y sale la tarjeta de ayuda rápida (sin Qt, para poder
probarlo).

La tarjeta entra deslizándose de izquierda a derecha, justo DEBAJO de la
insignia de Hey Cam y con su esquina de arriba a la izquierda alineada con el
borde izquierdo de la insignia, para que se sienta parte de ella. Luego se
queda unos segundos y se desvanece; también se desvanece rápido si se cierra
con la voz o con la X. Todas las tarjetas (timer, class flow, ...) usan estas
mismas cuentas.
"""

from collections import namedtuple

from core.layout import BOTTOM_RESERVE
from core.placement import SCREEN_MARGIN
from core.quick_help import GLOW, HELP_SECONDS, window_design_size

SLIDE_SECONDS = 0.30       # lo que tarda en deslizarse hasta su sitio
FADE_IN_SECONDS = 0.20     # aparece mientras se desliza
FADE_OUT_SECONDS = 0.40    # se desvanece al final de sus segundos
CLOSE_SECONDS = 0.18       # y más rápido si se cierra a mano
NEON_RISE_SECONDS = 0.12   # el neón de la insignia y la tarjeta enciende rápido
NEON_FADE_SECONDS = 0.70   # y, ya asentada la tarjeta, vuelve poco a poco a lo normal
DIM_SECONDS = 0.22         # los demás avisos se apagan igual que el fondo
DIM_LEVEL = 0.45           # y quedan a esta fracción de su opacidad
FLOAT_RISE = 36            # cuánto sube (diseño) la tarjeta "float" al aparecer
GAP = 14                   # espacio entre la insignia y la tarjeta (diseño)
MIN_SCALE = 0.25

# Dónde queda la tarjeta: la ventana (x, y, ancho, alto), la escala a la que se
# dibuja y `dx`, lo que hay que correr el dibujo hacia la izquierda dentro de la
# ventana (0, o un poco negativo si la ventana tuvo que pegarse al borde).
Placement = namedtuple("Placement", "x y width height scale dx dy")

# De dónde cuelga la ayuda: `rect` es (x, y, ancho, alto) del widget en pantalla;
# `mode` es "side" (debajo del widget, alineada a su borde izquierdo, entra
# deslizándose hacia la derecha), "drop" (centrada debajo del widget, baja desde
# él), "rise" (centrada encima del widget, sube desde él) o "left" (debajo,
# alineada al borde derecho del widget, entra deslizándose hacia la izquierda) o
# "float" (centrada en el rectángulo, aparece con fundido y sube un poco); `sharp` son las ventanas que se quedan nítidas y `neon(nivel)` enciende el
# neón del widget.
HelpAnchor = namedtuple(
    "HelpAnchor", "rect mode sharp neon hide release", defaults=((), None)
)   # hide: ventanas que desaparecen del todo mientras la ayuda está abierta;
#     release: función() que se llama al cerrarse la ayuda
MODES = ("side", "drop", "rise", "left", "float")


def _clamp01(value):
    return max(0.0, min(1.0, value))


def ease_out_cubic(t):
    """Arranca rápido y frena suave al llegar."""
    return 1.0 - (1.0 - _clamp01(t)) ** 3


def slide_progress(elapsed):
    """0 (fuera, a la izquierda) a 1 (en su sitio), con frenado suave."""
    return ease_out_cubic(elapsed / SLIDE_SECONDS)


def float_offset(progress, scale=1.0):
    """Píxeles que la tarjeta "float" está más abajo de su sitio: empieza
    FLOAT_RISE más abajo y sube hasta 0."""
    return round(FLOAT_RISE * scale * (1.0 - _clamp01(progress)))


def slide_offset(progress, window_width):
    """Cuántos píxeles a la izquierda de su sitio está el dibujo: con progreso 0
    queda entero fuera de la ventana; con 1, en su sitio (0)."""
    return -round(window_width * (1.0 - _clamp01(progress)))


def fade_out_factor(elapsed, closing=None):
    """1 (visible) a 0 (invisible) al final de los segundos de la tarjeta o
    cuando se está cerrando (`closing`: segundos desde que se pidió cerrar)."""
    factor = 1.0
    if elapsed > HELP_SECONDS - FADE_OUT_SECONDS:
        factor = _clamp01((HELP_SECONDS - elapsed) / FADE_OUT_SECONDS)
    if closing is not None:
        factor = min(factor, _clamp01(1.0 - closing / CLOSE_SECONDS))
    return factor


def window_opacity(elapsed, closing=None):
    """Opacidad de la ventana: aparece al entrar y se desvanece al salir."""
    return min(_clamp01(elapsed / FADE_IN_SECONDS), fade_out_factor(elapsed, closing))


def neon_level(elapsed, closing=None):
    """0 a 1: brillo neón compartido por la insignia y la tarjeta. Enciende al
    abrir, se mantiene mientras la tarjeta se desliza y luego se apaga hasta el
    borde normal. Al cerrar ya no hay neón."""
    if closing is not None:
        return 0.0
    rise = _clamp01(elapsed / NEON_RISE_SECONDS)
    fall = _clamp01((elapsed - SLIDE_SECONDS) / NEON_FADE_SECONDS)
    return rise * (1.0 - fall * fall * (3 - 2 * fall))


def dim_factor(elapsed, closing=None):
    """0 a 1: cuánto se apagan los demás avisos en pantalla mientras la ayuda
    está abierta (entra y sale a la vez que el fondo difuminado)."""
    return min(_clamp01(elapsed / DIM_SECONDS), fade_out_factor(elapsed, closing))


def dimmed_opacity(original, factor, level=DIM_LEVEL):
    """Opacidad de un aviso que se apaga: de `original` a `original` * `level`
    (DIM_LEVEL por defecto; 0 lo hace desaparecer del todo)."""
    return original * (1.0 - (1.0 - level) * _clamp01(factor))


def finished(elapsed, closing=None):
    """True cuando ya hay que quitar la tarjeta de la pantalla."""
    if elapsed >= HELP_SECONDS:
        return True
    return closing is not None and closing >= CLOSE_SECONDS


def is_animating(elapsed, closing=None):
    """True mientras algo se mueve o cambia de opacidad (hay que redibujar a
    ritmo de animación y no a ritmo de cuenta atrás)."""
    return (
        elapsed < SLIDE_SECONDS + NEON_FADE_SECONDS
        or closing is not None
        or elapsed > HELP_SECONDS - FADE_OUT_SECONDS
    )


def help_geometry(area, anchor, key, screen_scale, mode="side"):
    """Ventana de la tarjeta `key`, pegada al widget `anchor`.

    `area` es (izquierda, arriba, ancho, alto) de la pantalla del aula y
    `anchor` el (x, y, ancho, alto) del widget (sin su sombra). Con mode "side"
    la tarjeta va debajo, con su borde izquierdo en el del widget; con "left",
    debajo y con su borde derecho en el del widget; con "drop" va debajo y
    centrada; con "rise", encima y centrada. Entre el widget y la
    tarjeta quedan GAP. Si no cabe, se achica; si el widget está muy cerca de
    un borde, la tarjeta se corre lo mínimo. La ventana nunca tapa al widget.
    """
    design_w, design_h = window_design_size(key)
    left, top, area_w, area_h = area
    ax, ay, aw, ah = anchor
    bottom = top + area_h - BOTTOM_RESERVE
    right = left + area_w - SCREEN_MARGIN

    glow0 = GLOW * screen_scale
    if mode == "rise":
        free_h = (ay - GAP * screen_scale + glow0) - (top + SCREEN_MARGIN - glow0)
    elif mode == "float":
        free_h = bottom - top - FLOAT_RISE * screen_scale
    else:
        free_h = bottom - (ay + ah + GAP * screen_scale - glow0)
    free_w = right - (ax - glow0 if mode == "side" else left)
    scale = min(screen_scale, free_h / design_h, free_w / design_w)
    scale = max(MIN_SCALE, scale)

    glow = GLOW * scale
    win_w = round(design_w * scale)
    win_h = round(design_h * scale)
    card_w = design_w * scale - 2 * glow

    # el dibujo de la tarjeta (con su resplandor) empieza en `x_ideal`
    if mode == "side":
        x_ideal = min(ax - glow, right - card_w - glow)
    elif mode == "left":
        card_left = min(ax + aw - card_w, right - card_w)
        x_ideal = max(left + SCREEN_MARGIN, card_left) - glow
    else:
        card_left = ax + aw / 2 - card_w / 2
        card_left = max(left + SCREEN_MARGIN, min(card_left, right - card_w))
        x_ideal = card_left - glow
    rise_px = round(FLOAT_RISE * scale) if mode == "float" else 0
    if mode == "rise":
        y_ideal = round(ay - GAP * scale + glow - win_h)
        y_ideal = max(top, y_ideal)
    elif mode == "float":
        card_h = design_h * scale - 2 * glow
        y_ideal = round(ay + ah / 2 - card_h / 2 - glow)
        y_ideal = max(top, min(y_ideal, bottom - win_h - rise_px + round(glow)))
        win_h += rise_px   # espacio para que la tarjeta suba al aparecer
    else:
        y_ideal = round(ay + ah + GAP * scale - glow)
        y_ideal = max(top, min(y_ideal, bottom + round(glow) - win_h))

    x = round(x_ideal)
    y = y_ideal
    dx = dy = 0
    if x < left:
        # la ventana no sale de la pantalla: el resplandor de ese lado se recorta
        dx = x - left
        x = left
        win_w += dx
    if mode in ("drop", "left") and y < ay + ah:
        # la ventana no tapa el widget del que cuelga: el resplandor se recorta
        dy = y - round(ay + ah)
        y = round(ay + ah)
        win_h += dy
    if x + win_w > left + area_w:
        # el resplandor del lado derecho no sale de la pantalla
        win_w = left + area_w - x
    if x + win_w > left + area_w:
        # el resplandor del lado derecho no sale de la pantalla
        win_w = left + area_w - x
    if mode == "rise" and y + win_h > ay:
        # lo mismo por abajo: la ventana termina donde empieza el widget
        win_h = round(ay) - y
    return Placement(x, y, win_w, win_h, scale, dx, dy)
