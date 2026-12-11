"""Como se reparten los estudiantes en la lista del Leaderboard (sin Qt)."""

TWO_COLUMNS_FROM = 520   # ancho (px) desde el que caben dos columnas


def columns_for(width):
    """Una o dos columnas segun el ancho disponible."""
    return 2 if width >= TWO_COLUMNS_FROM else 1


def grid_cell(index, count, columns):
    """(fila, columna) del estudiante 'index' entre 'count'. Con dos columnas la
    primera queda un poco mas larga, como en el marcador grande."""
    if columns <= 1 or count <= 1:
        return index, 0
    half = (count + 1) // 2
    return (index, 0) if index < half else (index - half, 1)


def amount_text(label, sign, amount):
    """Texto de un boton de accion: 'Add ticket (+3)'."""
    mark = "+" if sign > 0 else "−"
    return f"{label} ({mark}{amount})"
