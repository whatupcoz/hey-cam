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