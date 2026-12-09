import random
from dataclasses import dataclass

# Hay varias maneras de animar los grupos. Cada una es un "guion" (Timeline) que
# no sabe nada de ventanas: dice, para cada caja y cada instante, cómo se ve.
#   "deal"  : todas las cajas aparecen vacías y los nombres se reparten como cartas.
#   "slide" : la clásica; cada equipo entra al centro y se desliza a su lugar.
#   "fly"   : las cajas aparecen vacías y cada nombre vuela desde el centro a su equipo.
# El profesor elige una, o "random" (una distinta cada vez).

# Intro corta ("Creating groups...") antes de cualquier animación. Un clic la
# salta junto con la animación. Con 0 no hay intro.
INTRO_TIME = 0.9
INTRO_FADE = 0.15   # fracción de la intro en que el icono aparece y se va (0 a 1)

STYLES = ("deal", "slide", "fly")
CHOICES = ("random",) + STYLES      # lo que se guarda en la configuración
DEFAULT_CHOICE = "random"
LABELS = {"random": "Aleatoria", "deal": "Reparto", "slide": "Deslizar", "fly": "Volar"}

# ---- animación "slide" (la clásica) ----
# ---- tiempos de la animación, en segundos (se pueden ajustar) ----
SLIDE_FADE_BOX = 0.35     # el fondo de la caja aparece
SLIDE_NAME_DELAY = 0.1    # cuánto tarda en empezar a entrar el primer texto
SLIDE_NAME_FADE = 0.3     # lo que tarda cada nombre en aparecer del todo
SLIDE_NAME_GAP = 0.12    # tiempo entre un nombre y el siguiente
SLIDE_READ_TIME = 0.2     # los nombres quedan a la vista este tiempo antes de moverse
SLIDE_TIME = 0.5        # lo que tarda la caja en deslizarse a su lugar
SLIDE_OVERLAP = 0.5       # el siguiente equipo entra cuando la caja va a mitad del deslizamiento
SLIDE_MAX_TOTAL = 9.0    # si la animación saldría más larga, se acelera

# ---- animación "fly" (los nombres vuelan) ----
FLY_BOX_FADE = 0.35   # lo que tarda cada caja en aparecer del todo
FLY_BOX_GAP = 0.10    # tiempo entre una caja y la siguiente
FLY_PAUSE = 0.35      # pausa con todas las cajas vacías, antes de que salgan los nombres
FLY_TIME = 1.25       # lo que tarda cada nombre en volar a su lugar
FLY_GAP = 0.22        # tiempo entre la salida de un nombre y la del siguiente
FLY_FADE_IN = 0.2     # el nombre aparece del todo en este primer tramo del vuelo (0 a 1)
FLY_MAX_TOTAL = 9.0   # si la animación saldría más larga, se acelera

# ---- animación "deal" (reparto) ----
# ---- tiempos de la animación, en segundos (se pueden ajustar) ----
# Orden: 1) todas las cajas aparecen en su lugar, vacías;
#        2) los nombres se reparten uno por uno, como cartas (el primer
#           integrante de cada equipo, luego el segundo, etc.).
DEAL_BOX_FADE = 0.35     # lo que tarda cada caja en aparecer del todo
DEAL_BOX_GAP = 0.10      # tiempo entre una caja y la siguiente
DEAL_PAUSE = 0.35        # pausa con todas las cajas vacías, antes de repartir
DEAL_NAME_FADE = 0.35    # lo que tarda cada nombre en aparecer del todo
DEAL_GAP = 0.18     # tiempo entre un nombre y el siguiente
DEAL_MAX_TOTAL = 8.0     # si la animación saldría más larga, se acelera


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
    slide: float        # 0 = en el centro, 1 = en su lugar (ahora siempre 1)
    # Solo en "fly": cuánto del vuelo ha hecho cada línea (0 = en el centro,
    # 1 = ya en su lugar). Vacío en las demás animaciones.
    line_progress: tuple = ()


class SlideTimeline:
    """El guion de la animación de los grupos. No sabe nada de ventanas: solo
    dice, para cada caja y cada instante, cómo debe verse.

    line_counts: cuántas líneas tiene cada caja (título + nombres).
    """

    def __init__(self, line_counts, max_total=SLIDE_MAX_TOTAL):
        self.line_counts = list(line_counts)

        starts, slides = [], []
        cursor = 0.0
        for lines in self.line_counts:
            names_end = SLIDE_NAME_DELAY + (lines - 1) * SLIDE_NAME_GAP + SLIDE_NAME_FADE
            slide_start = names_end + SLIDE_READ_TIME
            starts.append(cursor)
            slides.append(slide_start)
            cursor += slide_start + SLIDE_OVERLAP * SLIDE_TIME

        natural_total = max(
            (s + slide + SLIDE_TIME for s, slide in zip(starts, slides)),
            default=0.0,
        )
        # Si saldría más larga que el máximo, todo se acelera por igual
        self.scale = min(1.0, max_total / natural_total) if natural_total > 0 else 1.0

        self.fade_box = SLIDE_FADE_BOX * self.scale
        self.name_delay = SLIDE_NAME_DELAY * self.scale
        self.name_fade = SLIDE_NAME_FADE * self.scale
        self.name_gap = SLIDE_NAME_GAP * self.scale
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


def deal_order(line_counts):
    """El orden en que se reparten los nombres, como cartas: primero el
    integrante 1 de cada equipo, luego el 2, etc. Devuelve (caja, línea)."""
    order = []
    deepest = max(line_counts, default=1)
    for line in range(1, deepest):
        for index, lines in enumerate(line_counts):
            if line < lines:
                order.append((index, line))
    return order


class DealTimeline:
    """El guion de la animación de los grupos. No sabe nada de ventanas: solo
    dice, para cada caja y cada instante, cómo debe verse.

    line_counts: cuántas líneas tiene cada caja (título + nombres).
    """

    def __init__(self, line_counts, max_total=DEAL_MAX_TOTAL):
        self.line_counts = list(line_counts)
        boxes = len(self.line_counts)

        box_starts = [index * DEAL_BOX_GAP for index in range(boxes)]
        boxes_end = (boxes - 1) * DEAL_BOX_GAP + DEAL_BOX_FADE if boxes else 0.0
        names_start = boxes_end + DEAL_PAUSE

        # name_starts[caja][línea]; la línea 0 (título) sale con la caja
        name_starts = [[box_starts[i]] + [0.0] * (lines - 1)
                       for i, lines in enumerate(self.line_counts)]
        dealt = deal_order(self.line_counts)
        for order, (index, line) in enumerate(dealt):
            name_starts[index][line] = names_start + order * DEAL_GAP
        order = len(dealt)

        if order:
            natural_total = names_start + (order - 1) * DEAL_GAP + DEAL_NAME_FADE
        else:
            natural_total = boxes_end

        # Si saldría más larga que el máximo, todo se acelera por igual
        self.scale = min(1.0, max_total / natural_total) if natural_total > 0 else 1.0

        self.box_fade = DEAL_BOX_FADE * self.scale
        self.name_fade = DEAL_NAME_FADE * self.scale
        self.starts = [s * self.scale for s in box_starts]
        self.name_starts = [[s * self.scale for s in row] for row in name_starts]
        self.boxes_done = boxes_end * self.scale
        self.total = natural_total * self.scale

    def state_at(self, index, time):
        """Cómo se ve la caja número 'index' en el segundo 'time'."""
        lines = self.line_counts[index]
        if time < self.starts[index]:
            return CardState(False, 0.0, tuple(0.0 for _ in range(lines)), 1.0)

        box_alpha = clamp01((time - self.starts[index]) / self.box_fade)
        line_alphas = [box_alpha]  # el título aparece junto con la caja
        for line in range(1, lines):
            line_alphas.append(
                clamp01((time - self.name_starts[index][line]) / self.name_fade)
            )
        return CardState(True, box_alpha, tuple(line_alphas), 1.0)


class FlyTimeline:
    """Las cajas aparecen vacías y luego cada nombre vuela desde el centro de
    la ventana hasta su lugar, uno tras otro (en el orden del reparto)."""

    def __init__(self, line_counts, max_total=FLY_MAX_TOTAL):
        self.line_counts = list(line_counts)
        boxes = len(self.line_counts)

        box_starts = [index * FLY_BOX_GAP for index in range(boxes)]
        boxes_end = (boxes - 1) * FLY_BOX_GAP + FLY_BOX_FADE if boxes else 0.0
        names_start = boxes_end + FLY_PAUSE

        name_starts = [[box_starts[i]] + [0.0] * (lines - 1)
                       for i, lines in enumerate(self.line_counts)]
        dealt = deal_order(self.line_counts)
        for order, (index, line) in enumerate(dealt):
            name_starts[index][line] = names_start + order * FLY_GAP

        if dealt:
            natural_total = names_start + (len(dealt) - 1) * FLY_GAP + FLY_TIME
        else:
            natural_total = boxes_end

        self.scale = min(1.0, max_total / natural_total) if natural_total > 0 else 1.0

        self.box_fade = FLY_BOX_FADE * self.scale
        self.fly_time = FLY_TIME * self.scale
        self.starts = [s * self.scale for s in box_starts]
        self.name_starts = [[s * self.scale for s in row] for row in name_starts]
        self.boxes_done = boxes_end * self.scale
        self.total = natural_total * self.scale

    def state_at(self, index, time):
        """Cómo se ve la caja número 'index' en el segundo 'time'."""
        lines = self.line_counts[index]
        if time < self.starts[index]:
            return CardState(
                False, 0.0, tuple(0.0 for _ in range(lines)), 1.0,
                tuple(0.0 for _ in range(lines)),
            )

        box_alpha = clamp01((time - self.starts[index]) / self.box_fade)
        alphas = [box_alpha]       # el título aparece junto con la caja
        progress = [1.0]
        for line in range(1, lines):
            flown = clamp01((time - self.name_starts[index][line]) / self.fly_time)
            progress.append(ease_in_out_cubic(flown))
            alphas.append(clamp01(flown / FLY_FADE_IN))
        return CardState(True, box_alpha, tuple(alphas), 1.0, tuple(progress))


def intro_progress(elapsed, intro_time=INTRO_TIME):
    """Cuánto de la intro ha pasado (0 a 1), o None si ya terminó (o no hay)."""
    if intro_time <= 0 or elapsed >= intro_time:
        return None
    return clamp01(elapsed / intro_time)


def intro_alpha(progress):
    """Visibilidad del icono y del texto de la intro: aparece al empezar y se
    desvanece al terminar."""
    return clamp01(min(progress, 1.0 - progress) / INTRO_FADE)


def resolve_style(choice, last=None, rng=None):
    """De la opción elegida ("random", "deal" o "slide") al estilo concreto.
    Con "random" se evita repetir el mismo estilo que la vez anterior."""
    if choice in STYLES:
        return choice
    rng = rng or random
    options = [style for style in STYLES if style != last] or list(STYLES)
    return rng.choice(options)


def make_timeline(style, line_counts):
    """El guion del estilo pedido (si no se conoce, el de reparto)."""
    if style == "slide":
        return SlideTimeline(line_counts)
    if style == "fly":
        return FlyTimeline(line_counts)
    return DealTimeline(line_counts)
