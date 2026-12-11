"""Contenido de la pagina Help: una categoria por funcion, con sus comandos de
voz, explicaciones y notas.

Los comandos del Timer salen de command_help(), asi que no se desactualizan.
El resto son las frases reales de cada funcion (las mismas listas blancas que
usa el reconocedor), con la explicacion en ingles para el profesor.
"""

from dataclasses import dataclass, field

from core.command_processor import command_help

CATEGORY_KEYS = (
    "voice", "timer", "classflow", "leaderboard", "rewards", "grouping",
    "vocabulary",
)


@dataclass(frozen=True)
class Section:
    title: str
    commands: tuple
    note: str = ""


@dataclass(frozen=True)
class Category:
    key: str
    label: str          # el texto del selector
    icon: str
    title: str
    subtitle: str
    sections: tuple
    notes: tuple = ()   # la barra de abajo
    steps: tuple = field(default_factory=tuple)  # pasos numerados (Voice & Setup)


def primary(label):
    """'start the timer (o: start timer)' -> 'start the timer'."""
    return label.split("  (")[0].split(" (o:")[0].strip()


def _timer_phrases():
    """{inicio del titulo en command_help: [frases principales]}."""
    result = {}
    for title, phrases in command_help():
        result[title] = [primary(p) for p in phrases]
    return result


def _find(groups, prefix):
    for title, phrases in groups.items():
        if title.startswith(prefix):
            return tuple(phrases)
    return ()


def build_categories(wake_phrase):
    groups = _timer_phrases()
    wake = wake_phrase

    voice = Category(
        "voice", "Voice & Setup", "mic", "Voice & Setup",
        "How to talk to Hey Cam, from any window.",
        (
            Section(
                "Show and hide pieces",
                _find(groups, "Mostrar u ocultar"),
                "Each piece can be hidden separately: hide class flow, hide "
                "vocabulary, hide tickets, hide groups, hide leaderboard "
                "(same with show).",
            ),
            Section(
                "Clear the screen",
                _find(groups, "Despejar"),
                "Students see a clean screen. A running timer stays visible.",
            ),
            Section(
                "Quick help cards",
                _find(groups, "Ayuda rápida"),
                "A card with the most useful phrases appears for 10 seconds. "
                "“close help” closes it earlier.",
            ),
        ),
        (
            "Only these phrases work, exactly as written. If Hey Cam does not "
            "understand you, say it again. Choose your microphone in Settings.",
        ),
        (
            "Press F8 from any window.",
            f"Say the activation phrase: “{wake}”.",
            "Wait for the beep: Hey Cam is listening.",
            "Say the command you want.",
        ),
    )

    timer = Category(
        "timer", "Timer", "timer", "Timer",
        "Voice commands to start, control and adjust the timer.",
        (
            Section("Basic Commands", _find(groups, "Control del timer")),
            Section("Start with a Duration", _find(groups, "Iniciar con")),
            Section("Add or Subtract Time", _find(groups, "Sumar o restar")),
            Section(
                "Set a Duration",
                _find(groups, "Fijar la duración"),
                "Sets the time without starting it.",
            ),
        ),
        (
            "You can say any duration, for example: “set twenty seconds” or "
            "“set forty five minutes”. It works the same with add, subtract "
            "and start (“start a ten second timer”).",
        ),
    )

    classflow = Category(
        "classflow", "Class Flow", "layers", "Class Flow",
        "Run your class stage by stage.",
        (
            Section(
                "Run the class",
                (
                    "start class",
                    "pause class",
                    "resume class",
                ),
                "“start class” opens the class setup. Pause and resume work "
                "once the class is running.",
            ),
            Section(
                "Jump to a stage",
                ("i'm in analysis",),
                "Say “i'm in” plus the name of any stage of your plan. "
                "“Warm-up” is said “warm up”.",
            ),
            Section(
                "Show or hide it",
                ("show class flow", "hide class flow", "class flow help"),
                "Hiding it only removes it from the projected screen: the "
                "class keeps going.",
            ),
        ),
        ("The stage bar is shown to students only if Class Flow is Visible in Settings.",),
    )

    leaderboard = Category(
        "leaderboard", "Leaderboard", "trophy", "Leaderboard",
        "Give tickets and freezes without touching the mouse.",
        (
            Section(
                "Open the leaderboard",
                (
                    "show tracker",
                    "hide tracker",
                    "display leaderboard",
                    "hide leaderboard",
                ),
                "“show tickets” and “hide tickets” also work.",
            ),
            Section(
                "Tickets and freezes",
                (
                    "three tickets to number seven",
                    "freeze number seven",
                    "unfreeze number seven",
                    "undo",
                ),
                "From one to ten tickets, to students 1 to 20. Starting with "
                "“give” also works (“give three tickets to number seven”). "
                "“undo” reverses the last action.",
            ),
            Section("Help", ("leaderboard help",)),
        ),
        ("Students are called by number, never by name, so the voice commands stay short.",),
    )

    rewards = Category(
        "rewards", "Rewards", "gift", "Rewards",
        "Run Reward Time at the end of class.",
        (
            Section(
                "Reward Time",
                (
                    "reward time",
                    "remove student four",
                    "reveal the winner",
                    "pass prize",
                    "confirm prize",
                    "close reward time",
                ),
                "In this order: start, remove anyone who does not want the "
                "prize, reveal, then confirm or pass.",
            ),
            Section(
                "What each one does",
                (),
                "“pass prize”: the winner does not want it, a new draw is "
                "made at no cost. “confirm prize”: it was delivered and the "
                "tickets are charged. “close reward time”: nothing is "
                "delivered and the prize stays for next time.",
            ),
        ),
        (
            "Reward Time starts only when it is due and you already chose the "
            "next reward in Rewards. A reward out of stock cannot be started.",
        ),
    )

    grouping = Category(
        "grouping", "Grouping", "users", "Smart Grouping",
        "Create balanced groups by voice.",
        (
            Section(
                "Create groups",
                (
                    "create groups of three",
                    "make pairs",
                    "reshuffle the groups",
                    "confirm the groups",
                ),
                "Group sizes from two to six.",
            ),
            Section(
                "Show them to students",
                (
                    "display groups",
                    "show me the groups again",
                    "hide groups",
                    "show me yellow team",
                ),
                "There are nine team colors: say any of them.",
            ),
            Section("Help", ("groups help",)),
        ),
        ("Groups use the student levels you set in Smart Grouping. Present students only.",),
    )

    vocabulary = Category(
        "vocabulary", "Vocabulary", "book-open", "Vocabulary Flow",
        "Ask for a word and control the class vocabulary.",
        (
            Section(
                "Ask for a word",
                (
                    "what's the meaning of harbor",
                    "phrasal verb pick up",
                    "compound noun ice cream",
                    "adjective crowded",
                    "profession software engineering",
                ),
                "Also: “what does harbor mean”, “define harbor”. Types: noun, "
                "verb, adjective, adverb, phrasal verb, compound noun, "
                "expression, profession.",
            ),
            Section(
                "Control the words",
                (
                    "next word",
                    "previous word",
                    "pause vocabulary",
                    "resume vocabulary",
                    "hide definitions",
                    "show definitions",
                    "repeat the example",
                    "change image",
                    "remove word",
                ),
            ),
            Section(
                "Review the class",
                (
                    "show the word list",
                    "hide the word list",
                    "vocabulary help",
                ),
                "The word list shows every word of today, to review at the end.",
            ),
        ),
        (
            "A word that is not in your list only works with “what's the "
            "meaning of …”. If a word looks like another one, numbered options "
            "appear: say “option one” … “option four”, or “cancel options”.",
        ),
    )

    return (voice, timer, classflow, leaderboard, rewards, grouping, vocabulary)


def command_icon(phrase):
    """El icono de una fila de comando, segun lo que hace."""
    first = phrase.split()[0] if phrase.split() else ""
    if first == "add":
        return "plus"
    if first == "subtract":
        return "minus"
    if first in ("pause", "hide", "remove", "close"):
        return {"pause": "pause", "hide": "eye-off"}.get(first, "x")
    if first in ("reset", "undo", "repeat", "reshuffle"):
        return "rotate-ccw"
    if first in ("show", "display"):
        return "eye"
    if first in ("resume", "start", "next"):
        return "play"
    return "play"
