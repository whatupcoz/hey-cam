from dataclasses import dataclass

# ---- tiempos de las transiciones, en segundos (se pueden ajustar) ----
ENTER_SECONDS = 0.5        # la tarjeta grande aparece
EXIT_SECONDS = 0.7         # la tarjeta grande se encoge y viaja hacia el widget
SLIDE_SECONDS = 0.5        # una palabra reemplaza a otra en el widget
FADE_IN_SECONDS = 0.4      # un elemento aparece desde cero
ENTER_START_SCALE = 0.92   # la tarjeta grande empieza un poco más pequeña
SLIDE_DISTANCE = 0.4       # cuánto se desplazan los textos (fracción del ancho)


def clamp01(value):
    return max(0.0, min(1.0, value))


def lerp(start, end, amount):
    return start + (end - start) * amount


def ease_out_cubic(progress):
    """Arranca rápido y frena suave: 0 -> 1."""
    return 1 - (1 - clamp01(progress)) ** 3


def ease_in_out_cubic(progress):
    """Arranca y frena suave: 0 -> 1."""
    progress = clamp01(progress)
    if progress < 0.5:
        return 4 * progress ** 3
    return 1 - ((-2 * progress + 2) ** 3) / 2


@dataclass(frozen=True)
class SpotlightFrame:
    """Cómo se ve la tarjeta grande en un instante."""

    alpha: float          # opacidad de la tarjeta grande
    scale: float          # tamaño al aparecer (de ENTER_START_SCALE a 1)
    travel: float         # 0 = en el centro, 1 = ya sobre el widget pequeño
    handoff_alpha: float  # opacidad con la que ya se ve el widget pequeño


def spotlight_frame(elapsed, total):
    """La tarjeta grande 'elapsed' segundos después de aparecer, cuando dura
    'total' segundos. Aparece con un fundido; en el último tramo se encoge,
    viaja hacia el widget pequeño y se desvanece mientras el widget aparece."""
    elapsed = max(0.0, elapsed)
    enter = ease_out_cubic(elapsed / ENTER_SECONDS)
    scale = lerp(ENTER_START_SCALE, 1.0, enter)

    travel = ease_in_out_cubic((elapsed - (total - EXIT_SECONDS)) / EXIT_SECONDS)
    fade_out = clamp01((travel - 0.4) / 0.6)
    alpha = enter * (1.0 - fade_out)
    handoff_alpha = clamp01((travel - 0.5) / 0.5)
    return SpotlightFrame(alpha, scale, travel, handoff_alpha)


@dataclass(frozen=True)
class SlideFrame:
    """Cómo se ven la palabra que sale y la que entra en el widget."""

    old_offset: float  # fracción del ancho; negativo = hacia la izquierda
    old_alpha: float
    new_offset: float  # fracción del ancho; positivo = viene de la derecha
    new_alpha: float


def slide_progress(elapsed):
    """Avance (0 a 1) del cambio de una palabra a otra."""
    return clamp01(elapsed / SLIDE_SECONDS)


def slide_frame(progress):
    """Deslizamiento horizontal con fundido entre dos palabras."""
    amount = ease_in_out_cubic(progress)
    return SlideFrame(
        old_offset=-SLIDE_DISTANCE * amount,
        old_alpha=1.0 - amount,
        new_offset=SLIDE_DISTANCE * (1.0 - amount),
        new_alpha=amount,
    )


def fade_in_alpha(elapsed):
    """Opacidad de un elemento que aparece desde cero."""
    return ease_out_cubic(elapsed / FADE_IN_SECONDS)