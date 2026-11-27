from dataclasses import dataclass


@dataclass(frozen=True)
class Command:
    """Una acción de Hey Cam ya validada."""

    action: str      # por ejemplo "timer.start"
    value: int = 0   # segundos, cantidad o tamaño, cuando la acción lo necesita
    target: int = 0  # número de estudiante, cuando la acción lo necesita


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
    "show tracker": Command("tracker.show"),
    "hide tracker": Command("tracker.hide"),
    "display leaderboard": Command("tracker.board_show"),
    "hide leaderboard": Command("tracker.board_hide"),
}

# Versiones cortas: hacen exactamente lo mismo que la frase principal.
ALIASES = {
    "start timer": "start the timer",
    "pause timer": "pause the timer",
    "resume timer": "resume the timer",
    "reset timer": "reset the timer",
    "leaderboard on": "display leaderboard",
    "leaderboard off": "hide leaderboard",
}

# Lista blanca fija: frases principales y sus versiones cortas.
COMMANDS = {
    **CANONICAL,
    **{alias: CANONICAL[target] for alias, target in ALIASES.items()},
}

# ---------- comandos del seguimiento (dependen de los estudiantes) ----------

NUMBER_WORDS = [
    "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
    "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen",
    "sixteen", "seventeen", "eighteen", "nineteen", "twenty",
]
MAX_VOICE_NUMBER = len(NUMBER_WORDS)  # por voz solo se puede nombrar del 1 al 20
MAX_TICKETS = 10

GROUP_SIZES = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6}

_tracker_commands = {}


# Mismo orden que los colores de los equipos en interface/groups_display.py
TEAM_COLOR_NAMES = [
    "blue", "green", "orange", "purple", "red",
    "yellow", "turquoise", "pink", "gray",
]

def group_commands():
    """Frases para crear y manejar los grupos."""
    commands = {}
    for word, size in GROUP_SIZES.items():
        commands[f"create groups of {word}"] = Command("groups.create", size)
    commands["make pairs"] = Command("groups.create", 2)
    commands["reshuffle the groups"] = Command("groups.reshuffle")
    commands["confirm the groups"] = Command("groups.confirm")
    commands["display groups"] = Command("groups.show")
    commands["show me the groups again"] = Command("groups.show")
    commands["hide groups"] = Command("groups.hide")
    # Ver un solo equipo: el valor es la posición del color (0 = blue)
    for position, color in enumerate(TEAM_COLOR_NAMES):
        commands[f"show me {color} team"] = Command("groups.team", position)
        commands[f"display {color} team"] = Command("groups.team", position)
    return commands

def tracker_commands(numbers):
    """Frases de tickets, congelamientos y grupos para los estudiantes dados.

    Solo se incluyen los números que se pueden decir (1 a 20). Si no hay
    ninguno, no hay frases.
    """
    commands = {}
    for number in numbers:
        if not 1 <= number <= MAX_VOICE_NUMBER:
            continue
        word = NUMBER_WORDS[number - 1]
        commands[f"freeze number {word}"] = Command("tracker.freeze", 1, number)
        commands[f"unfreeze number {word}"] = Command("tracker.unfreeze", 1, number)
        for amount in range(1, MAX_TICKETS + 1):
            noun = "ticket" if amount == 1 else "tickets"
            phrase = f"give {NUMBER_WORDS[amount - 1]} {noun} to number {word}"
            commands[phrase] = Command("tracker.tickets", amount, number)
    if commands:
        commands["undo"] = Command("tracker.undo")
        commands.update(group_commands())
    return commands


def set_tracker_students(numbers):
    """Se llama cuando el seguimiento está abierto (con los números de sus
    estudiantes) o se cierra (con una lista vacía)."""
    global _tracker_commands
    _tracker_commands = tracker_commands(list(numbers))


# ---------- reconocimiento ----------


def normalize(text):
    """Minúsculas y espacios simples, para comparar sin diferencias tontas."""
    return " ".join(text.lower().split())


def parse_command(text):
    """Devuelve el Command si el texto coincide EXACTAMENTE con la lista
    blanca. En cualquier otro caso (vacío, [unk], fragmentos) devuelve None.
    """
    phrase = normalize(text)
    command = COMMANDS.get(phrase)
    if command is not None:
        return command
    return _tracker_commands.get(phrase)


def vosk_grammar():
    """Frases que se le entregan a Vosk, más [unk] para 'no es un comando'."""
    return list(COMMANDS) + list(_tracker_commands) + ["[unk]"]


# ---------- lista de ayuda ----------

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
    (
        "Seguimiento: abrir y mostrar el marcador",
        (
            "tracker.show",
            "tracker.hide",
            "tracker.board_show",
            "tracker.board_hide",
        ),
    ),
]

# Frases que solo existen con el seguimiento abierto (se muestran como ejemplo)
TRACKER_HELP_PATTERNS = [
    "give three tickets to number seven  (de 1 a 10 tickets; estudiantes 1 a 20)",
    "freeze number seven   /   unfreeze number seven",
    "undo  (deshace la última acción)",
    "create groups of three  (de dos a seis; o: make pairs)",
    "reshuffle the groups   /   confirm the groups",
    "display groups (o: show me the groups again)   /   hide groups",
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

    groups.append(("Con el seguimiento abierto", list(TRACKER_HELP_PATTERNS)))
    return groups