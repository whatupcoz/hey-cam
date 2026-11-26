from dataclasses import dataclass


@dataclass(frozen=True)
class Command:
    """Una acción de Hey Cam ya validada."""

    action: str     # por ejemplo "timer.start"
    value: int = 0  # segundos, cuando la acción lo necesita


# Lista blanca: solo estas frases pueden ejecutar acciones.
COMMANDS = {
    "start the timer": Command("timer.start"),
    "pause the timer": Command("timer.pause"),
    "resume the timer": Command("timer.resume"),
    "reset the timer": Command("timer.reset"),
    "add one minute": Command("timer.add", 60),
    "subtract one minute": Command("timer.subtract", 60),
    "add thirty seconds": Command("timer.add", 30),
    "subtract thirty seconds": Command("timer.subtract", 30),
    "set one minute": Command("timer.set", 60),
    "set two minutes": Command("timer.set", 120),
    "set three minutes": Command("timer.set", 180),
    "set five minutes": Command("timer.set", 300),
    "set ten minutes": Command("timer.set", 600),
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