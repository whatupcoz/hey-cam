"""Tarjetas de ayuda rápida (sin Qt): qué frases muestra cada una y de qué tamaño.

El profesor dice "timer help", "class flow help", etc. y en la pantalla del aula
aparece unos segundos una tarjeta con las frases más útiles de esa función;
"close help" la cierra antes. Todos los textos viven AQUÍ, en un solo lugar:
tests/test_quick_help.py comprueba que cada frase de cada tarjeta sea un comando
real, para que la ayuda no se desactualice.
"""

from collections import namedtuple

HELP_SECONDS = 10       # la tarjeta se cierra sola a los 10 s

# Medidas de diseño (a escala 1.0 = pantalla de 1920x1080). La tarjeta mide
# DESIGN_WIDTH x topic_height(); la ventana le suma GLOW por cada lado para el
# resplandor del borde.
DESIGN_WIDTH = 1000
HEADER_H = 92
ROW_H = 68
FOOTER_H = 54
GLOW = 22
PILL_X = 26
PILL_W = 560
X_SIZE = 52          # el botón X de arriba a la derecha
X_MARGIN = 14

# phrases: lo que se muestra; checks: frases exactas que deben ser comandos
Row = namedtuple("Row", "phrases checks note")
Topic = namedtuple("Topic", "spoken title rows")

TOPICS = {
    "timer": Topic("timer", "Timer help", (
        Row(("start a five minute timer",), ("start a five minute timer",),
            "sets and starts it (any length)"),
        Row(("set five minutes", "reset the timer"),
            ("set five minutes", "reset the timer"),
            "set the time, or start over"),
        Row(("pause the timer", "resume the timer"),
            ("pause the timer", "resume the timer"),
            "stop it and go on"),
    )),
    "class_flow": Topic("class flow", "Class Flow help", (
        Row(("start class",), ("start class",), "open the class preparation"),
        Row(("i'm in <stage name>",), ("i'm in analysis",),
            "jump to a stage by its name"),
        Row(("hide class flow", "show class flow"),
            ("hide class flow", "show class flow"),
            "hide or show the bar"),
    )),
    "leaderboard": Topic("leaderboard", "Leaderboard help", (
        Row(("three tickets to number seven",),
            ("three tickets to number seven", "give three tickets to number seven"),
            "1 to 10 tickets, students 1 to 20"),
        Row(("freeze number seven", "unfreeze number seven"),
            ("freeze number seven", "unfreeze number seven"),
            "freeze or unfreeze a student"),
        Row(("display leaderboard", "hide leaderboard"),
            ("display leaderboard", "hide leaderboard"),
            "show or hide the big scoreboard"),
    )),
    "groups": Topic("groups", "Groups help", (
        Row(("create groups of three", "make pairs"),
            ("create groups of three", "make pairs"),
            "2 to 6 per group, or pairs"),
        Row(("reshuffle the groups", "confirm the groups"),
            ("reshuffle the groups", "confirm the groups"),
            "mix again, or keep them"),
        Row(("show me yellow team",), ("show me yellow team",),
            "show one team (nine colors)"),
        Row(("display groups", "hide groups"),
            ("display groups", "hide groups"),
            "show or hide the teams"),
    )),
    "vocabulary": Topic("vocabulary", "Vocabulary help", (
        Row(("what's the meaning of harbor",),
            ("what's the meaning of harbor",), "show a word"),
        Row(("phrasal verb pick up",), ("phrasal verb pick up",),
            "say the type first (new phrases too)"),
        Row(("option one ... four", "cancel options"),
            ("option one", "option four", "cancel options"),
            "choose when it asks which word"),
        Row(("hide definitions", "show definitions"),
            ("hide definitions", "show definitions"),
            "small widget or with details"),
        Row(("show the word list", "hide the word list"),
            ("show the word list", "hide the word list"),
            "all of today's words"),
        Row(("repeat the example", "pause vocabulary"),
            ("repeat the example", "pause vocabulary"),
            "say it again, or pause"),
    )),
    "hands_up": Topic("hands up", "Hands Up help", (
        Row(("next student",), ("next student",),
            "call the first hand; the rest move up"),
        Row(("clear the queue",), ("clear the queue", "clear hands up"),
            "empty the queue and start over"),
        Row(("show hands up", "hide hands up"),
            ("show hands up", "hide hands up"),
            "full list, or just the characters"),
        Row(("turn the camera on", "turn the camera off"),
            ("turn the camera on", "turn the camera off"),
            "raised cards join the queue"),
    )),
    "screen": Topic("screen", "Screen help", (
        Row(("clear the screen", "restore the screen"),
            ("clear the screen", "restore the screen"),
            "hide everything, bring it back"),
        Row(("hide controls", "show controls"),
            ("hide controls", "show controls"),
            "hide or show the teacher panel"),
    )),
}

# "timer help" -> "timer", "class flow help" -> "class_flow", ...
TOPIC_PHRASES = {f"{topic.spoken} help": key for key, topic in TOPICS.items()}
CLOSE_PHRASE = "close help"


def quoted(row):
    """Lo que se lee en la fila: cada frase entre comillas, separadas por /."""
    return "  /  ".join(f"“{phrase}”" for phrase in row.phrases)


def topic_height(key):
    """Alto de diseño de la tarjeta: crece con el número de filas."""
    return HEADER_H + len(TOPICS[key].rows) * ROW_H + FOOTER_H


def window_design_size(key):
    """Tamaño de diseño de la ventana: la tarjeta más el margen del resplandor."""
    return DESIGN_WIDTH + 2 * GLOW, topic_height(key) + 2 * GLOW


def fit_scale(screen_scale, key, main_width, main_height):
    """Escala con la que se dibuja la tarjeta: la de la pantalla, o menos si no
    cabe en el área libre de abajo de la banda de arriba."""
    width, height = window_design_size(key)
    scale = min(
        screen_scale,
        main_width * 0.92 / width,
        main_height / height,
    )
    return max(0.25, scale)


def card_size(key, scale):
    """(ancho, alto) en píxeles de la ventana a la escala dada."""
    width, height = window_design_size(key)
    return round(width * scale), round(height * scale)


def close_button_rect():
    """(x, y, ancho, alto) del botón X en medidas de diseño de la ventana."""
    return (
        GLOW + DESIGN_WIDTH - X_MARGIN - X_SIZE,
        GLOW + X_MARGIN,
        X_SIZE,
        X_SIZE,
    )


def hit_close(x, y, padding=6):
    """True si el punto (en medidas de diseño de la ventana) cae en el botón X
    (con un poco de margen para que sea fácil de acertar)."""
    left, top, width, height = close_button_rect()
    return (
        left - padding <= x <= left + width + padding
        and top - padding <= y <= top + height + padding
    )


def remaining(elapsed):
    """Fracción (1 a 0) del tiempo que le queda a la tarjeta."""
    return max(0.0, min(1.0, 1.0 - elapsed / HELP_SECONDS))
