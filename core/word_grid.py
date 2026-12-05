"""Cómo se reparten las palabras de hoy en una cuadrícula que cabe entera.

Sin Qt: solo cuentas. Cada casilla tiene un tamaño de diseño (CELL_W x CELL_H)
y se reduce o agranda por igual; la cuadrícula elige cuántas columnas dan la
casilla más grande posible dentro del área. Las coordenadas son del área
(0, 0 = esquina de arriba a la izquierda).
"""

import math
from dataclasses import dataclass

GAP = 16.0                 # espacio entre casillas
CELL_W, CELL_H = 320.0, 330.0   # tamaño de diseño de una casilla
MAX_SCALE = 1.5            # con pocas palabras, las casillas no crecen más
DETAILS_MIN_SCALE = 0.6    # más chica que esto, la casilla solo lleva imagen y palabra


@dataclass(frozen=True)
class Grid:
    columns: int
    rows: int
    scale: float
    cell_width: float
    cell_height: float


def best_grid(count, width, height, gap=GAP):
    """La cuadrícula con la casilla más grande en la que caben `count` palabras
    dentro de un área de width x height."""
    if count < 1:
        raise ValueError("Tiene que haber al menos una palabra.")
    best = None
    for columns in range(1, count + 1):
        rows = math.ceil(count / columns)
        cell_w = (width - (columns - 1) * gap) / columns
        cell_h = (height - (rows - 1) * gap) / rows
        if cell_w <= 0 or cell_h <= 0:
            continue
        scale = min(cell_w / CELL_W, cell_h / CELL_H)
        if best is None or scale > best[0] + 1e-9:
            best = (scale, columns, rows)
    if best is None:
        raise ValueError("El área es demasiado pequeña para la cuadrícula.")
    scale, columns, rows = best
    scale = min(scale, MAX_SCALE)
    return Grid(columns, rows, scale, CELL_W * scale, CELL_H * scale)


def cell_rects(grid, count, width, height, gap=GAP):
    """(x, y, ancho, alto) de cada casilla, con toda la cuadrícula centrada en el
    área y la última fila centrada si no está llena."""
    cell_w, cell_h = grid.cell_width, grid.cell_height
    total_w = grid.columns * cell_w + (grid.columns - 1) * gap
    total_h = grid.rows * cell_h + (grid.rows - 1) * gap
    left = (width - total_w) / 2
    top = (height - total_h) / 2
    rects = []
    for index in range(count):
        row, column = divmod(index, grid.columns)
        in_row = grid.columns if row < grid.rows - 1 else count - (grid.rows - 1) * grid.columns
        row_left = left + (grid.columns - in_row) * (cell_w + gap) / 2
        rects.append((
            row_left + column * (cell_w + gap),
            top + row * (cell_h + gap),
            cell_w,
            cell_h,
        ))
    return rects


def show_details(grid):
    """True si las casillas son lo bastante grandes para llevar la definición."""
    return grid.scale >= DETAILS_MIN_SCALE
