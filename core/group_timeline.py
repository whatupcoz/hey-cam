from dataclasses import dataclass

# ---- tiempos de la animación, en segundos (se pueden ajustar) ----
FADE_BOX = 0.35     # el fondo de la caja aparece
NAME_DELAY = 0.15   # cuánto tarda en empezar a entrar el primer texto
NAME_FADE = 0.45    # lo que tarda cada nombre en aparecer del todo
NAME_GAP = 0.25     # tiempo entre un nombre y el siguiente
READ_TIME = 1.0     # los nombres quedan a la vista este tiempo antes de moverse
SLIDE_TIME = 0.6    # lo que tarda la caja en deslizarse a su lugar
OVERLAP = 0.5       # el siguiente equipo entra cuando la caja va a mitad del deslizamiento
MAX_TOTAL = 14.0    # si la animación saldría más larga, se acelera


def clamp01(value):
    return max(0.0, min(1.0, value))


def ease_in_out_cubic(progress):
    """Arranca y frena suave: 0 -> 1."""
    progress = clamp01(progress)
    if progress < 0.5:
        return 4 * progress ** 3
    return 1 - ((-2 * progress + 2) ** 3) / 2


@dataclass(frozen=True)
class CardState:
    """Cómo se ve una caja en un instante dado."""

    visible: bool
    box_alpha: float    # 0 = fondo invisible, 1 = fondo completo
    line_alphas: tuple  # lo visible que está cada línea (título y nombres)
    slide: float        # 0 = en el centro, 1 = en su lugar


class Timeline:
    """El guion de la animación de los grupos. No sabe nada de ventanas: solo
    dice, para cada caja y cada instante, cómo debe verse.

    line_counts: cuántas líneas tiene cada caja (título + nombres).
    """

    def __init__(self, line_counts, max_total=MAX_TOTAL):
        self.line_counts = list(line_counts)

        starts, slides = [], []
        cursor = 0.0
        for lines in self.line_counts:
            names_end = NAME_DELAY + (lines - 1) * NAME_GAP + NAME_FADE
            slide_start = names_end + READ_TIME
            starts.append(cursor)
            slides.append(slide_start)
            cursor += slide_start + OVERLAP * SLIDE_TIME

        natural_total = max(
            (s + slide + SLIDE_TIME for s, slide in zip(starts, slides)),
            default=0.0,
        )
        # Si saldría más larga que el máximo, todo se acelera por igual
        self.scale = min(1.0, max_total / natural_total) if natural_total > 0 else 1.0

        self.fade_box = FADE_BOX * self.scale
        self.name_delay = NAME_DELAY * self.scale
        self.name_fade = NAME_FADE * self.scale
        self.name_gap = NAME_GAP * self.scale
        self.slide_time = SLIDE_TIME * self.scale
        self.starts = [s * self.scale for s in starts]
        # Cuándo empieza el deslizamiento, contado desde que aparece la caja
        self.slide_starts = [s * self.scale for s in slides]
        self.total = natural_total * self.scale

    def state_at(self, index, time):
        """Cómo se ve la caja número 'index' en el segundo 'time'."""
        lines = self.line_counts[index]
        local = time - self.starts[index]
        if local < 0:
            return CardState(False, 0.0, tuple(0.0 for _ in range(lines)), 0.0)

        box_alpha = clamp01(local / self.fade_box)
        line_alphas = tuple(
            clamp01((local - (self.name_delay + number * self.name_gap)) / self.name_fade)
            for number in range(lines)
        )
        slide = ease_in_out_cubic((local - self.slide_starts[index]) / self.slide_time)
        return CardState(True, box_alpha, line_alphas, slide)