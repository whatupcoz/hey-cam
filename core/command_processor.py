from dataclasses import dataclass


@dataclass(frozen=True)
class Command:
    """Una acción de Hey Cam ya validada."""

    action: str     # por ejemplo "timer.start"
    value: int = 0  # segundos, cuando la acción lo necesita


# Frases principales de la lista blanca.
CANONICAL = {
    "start the timer": Command("timer.start"),
    "pause the timer": Command("timer.pause"),
    "resume the timer": Command("timer.resume"),
    "reset the timer": Command("timer.reset"),
    "add one minute": Command("timer.add", 60),
    "add two minutes": Command("timer.add", 120),
    "add five minutes": Command("timer.add", 300),
    "add thirty seconds": Command("timer.add", 30),
    "subtract one minute": Command("timer.subtract", 60),
    "subtract thirty seconds": Command("timer.subtract", 30),
    "set one minute": Command("timer.set", 60),
    "set two minutes": Command("timer.set", 120),
    "set three minutes": Command("timer.set", 180),
    "set five minutes": Command("timer.set", 300),
    "set ten minutes": Command("timer.set", 600),
    "set fifteen minutes": Command("timer.set", 900),
    "set twenty minutes": Command("timer.set", 1200),
    "start a one minute timer": Command("timer.start_with", 60),
    "start a two minute timer": Command("timer.start_with", 120),
    "start a three minute timer": Command("timer.start_with", 180),
    "start a five minute timer": Command("timer.start_with", 300),
    "start a ten minute timer": Command("timer.start_with", 600),
    "show timer": Command("window.show"),
    "hide timer": Command("window.hide"),
    "hide controls": Command("window.compact"),
    "show controls": Command("window.full"),
}

# Versiones cortas: hacen exactamente lo mismo que la frase principal.
ALIASES = {
    "start timer": "start the timer",
    "pause timer": "pause the timer",
    "resume timer": "resume the timer",
    "reset timer": "reset the timer",
}

# Lista blanca completa: frases principales y sus versiones cortas.
COMMANDS = {
    **CANONICAL,
    **{alias: CANONICAL[target] for alias, target in ALIASES.items()},
}


def normalize(text):
    """Minúsculas y espacios simples, para comparar sin diferencias tontas."""
    return " ".join(text.lower().split())


def parse_command(text):
    """Devuelve el Command si el texto coincide EXACTAMENTE con la lista
    blanca. En cualquier otro caso (vacío, [unk], fragmentos) devuelve None.
    """
    return COMMANDS.get(normalize(text))


def vosk_grammar():
    """Frases que se le entregan a Vosk, más [unk] para 'no es un comando'."""
    return list(COMMANDS) + ["[unk]"]


# Grupos para la lista de ayuda que se muestra en pantalla
HELP_GROUPS = [
    (
        "Control del timer",
        ("timer.start", "timer.pause", "timer.resume", "timer.reset"),
    ),
    ("Iniciar con una duración", ("timer.start_with",)),
    ("Sumar o restar tiempo", ("timer.add", "timer.subtract")),
    ("Fijar la duración", ("timer.set",)),
    (
        "Mostrar u ocultar la ventana",
        ("window.show", "window.hide", "window.compact", "window.full"),
    ),
]


def command_help():
    """Lista de (título, [textos]) para mostrar al profesor.

    Se arma a partir de CANONICAL y ALIASES, así que la ayuda nunca se
    desactualiza. Cada versión corta se muestra junto a su frase principal.
    """
    aliases_of = {}
    for alias, target in ALIASES.items():
        aliases_of.setdefault(target, []).append(alias)

    def label(phrase):
        short = aliases_of.get(phrase)
        return f"{phrase} (o: {', '.join(short)})" if short else phrase

    grouped = set()
    groups = []
    for title, actions in HELP_GROUPS:
        phrases = [p for p, c in CANONICAL.items() if c.action in actions]
        grouped.update(phrases)
        if phrases:
            groups.append((title, [label(p) for p in phrases]))

    others = [label(p) for p in CANONICAL if p not in grouped]
    if others:
        groups.append(("Otros", others))
    return groups