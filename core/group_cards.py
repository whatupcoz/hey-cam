"""Los datos de las tarjetas "Your groups" de la preparacion de clase, sin
pantalla: nombre, cuantos estudiantes, la clase del curso y los codigos de
objetivos de esa clase."""

from dataclasses import dataclass

from core.course import TOTAL_LESSONS
from core.objectives_text import codes_text


@dataclass(frozen=True)
class GroupCard:
    id: int
    name: str
    students: int
    lesson: int
    objectives: str   # los codigos ("PAST, BE") o "" si no hay


def students_text(count):
    if count <= 0:
        return "No students yet"
    return "1 student" if count == 1 else f"{count} students"


def detail_text(card):
    """'17 students · Class 4 of 18'."""
    return f"{students_text(card.students)} · Class {card.lesson} of {TOTAL_LESSONS}"


def objectives_line(card):
    return card.objectives or "No objectives yet"


def build_cards(classes, student_count, lesson_of, objectives_of):
    """Una tarjeta por grupo. `classes` son objetos con id y name; las otras
    son funciones: student_count(id), lesson_of(id), objectives_of(id, clase)
    -> [(codigo, descripcion)]. Si no se pueden leer los objetivos, la tarjeta
    sale sin ellos."""
    cards = []
    for info in classes:
        lesson = lesson_of(info.id)
        try:
            objectives = codes_text(objectives_of(info.id, lesson))
        except Exception:
            objectives = ""
        cards.append(
            GroupCard(info.id, info.name, student_count(info.id), lesson, objectives)
        )
    return cards
