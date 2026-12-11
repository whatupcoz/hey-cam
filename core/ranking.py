from collections import namedtuple


def rank_students(students):
    """Ordena por tickets (de más a menos) y asigna una posición.

    Devuelve [(posición, estudiante)]. Quienes tienen los mismos tickets
    comparten posición y se ordenan por número. La posición siguiente al
    grupo empatado es la inmediata (1, 1, 2, 3...).
    """
    ordered = sorted(students, key=lambda s: (-s.tickets, s.number))
    distinct = sorted({s.tickets for s in students}, reverse=True)
    position_of = {value: index + 1 for index, value in enumerate(distinct)}
    return [(position_of[s.tickets], s) for s in ordered]


def medal(position, tickets):
    """Medalla para las posiciones 1 a 3. Con 0 tickets nadie la recibe."""
    if tickets <= 0:
        return ""
    return {1: "🥇", 2: "🥈", 3: "🥉"}.get(position, "")


# Una fila del marcador grande, ya decidida (sin Qt):
#   lead  = lo que va a la izquierda y MANDA: la medalla o el puesto (1, 2, 3...);
#           vacío sin ranking (orden por número): no hay puestos
#   chip  = el número del estudiante, pequeño y discreto ("#12"); sin ranking la
#           ventana lo muestra unos segundos y lo desvanece
Entry = namedtuple("Entry", "student lead medal chip")


def board_entries(students, ranked=True):
    """Las filas del marcador grande, en el orden en que se muestran.

    Sin ranking van por número, sin puestos ni medallas.
    Con ranking van de más a menos tickets; el puesto es el lugar en la lista
    (1, 2, 3...) y la medalla sigue los empates (quienes empatan en el podio
    llevan el mismo color). El número de cada estudiante se muestra aparte,
    pequeño, para que nadie lo confunda con el puesto.
    """
    if not ranked:
        ordered = list(students)
        return [Entry(s, "", "", f"#{s.number}") for s in ordered]
    entries = []
    for index, (position, student) in enumerate(rank_students(students)):
        mark = medal(position, student.tickets)
        lead = mark if mark else str(index + 1)
        entries.append(Entry(student, lead, mark, f"#{student.number}"))
    return entries
