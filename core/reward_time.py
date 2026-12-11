"""El Reward time: quien puede ganar el premio, el sorteo y la entrega.

Logica pura, sin pantalla ni base de datos. Pasos:
1. Entran al sorteo los estudiantes presentes que tienen tickets suficientes
   para pagar el premio (tickets actuales >= precio).
2. El docente saca por voz a quien no lo quiere ("remove student 4").
3. Se sortea entre los que quedan. Si el ganador no lo quiere, "pass prize" lo
   pasa y se sortea de nuevo entre el resto, sin costo.
4. Al confirmar la entrega el docente cobra el precio al ganador (eso lo hace
   quien llama; aqui solo se dice quien ganó).
5. Si nadie queda, el premio se guarda para el proximo Reward time.
"""

import random
from dataclasses import dataclass

from core.rewards import price_text

INTRO = "intro"          # se ve el premio y quienes pueden ganarlo
DRAWN = "drawn"          # ya hay un ganador, falta entregar
DELIVERED = "delivered"  # entregado: se cobraron los tickets
EMPTY = "empty"          # nadie puede o quiere el premio
CLOSED = "closed"        # el docente lo cerro sin entregar


# Qué hacer cuando la clase termina sola (ver auto_start_plan)
AUTO_SKIP = "skip"          # hoy no toca: no pasa nada
AUTO_NO_PRIZE = "no_prize"  # toca, pero no hay premio elegido: se avisa al docente
AUTO_NOBODY = "nobody"      # toca, pero nadie tiene tickets: se avisa, sin pantalla
AUTO_START = "start"        # toca y hay a quién sortear: empieza solo


def auto_start_plan(is_reward_day, has_prize, eligible_count):
    """Que hacer al terminar una clase completa. Solo empieza la pantalla de
    los estudiantes si de verdad hay un sorteo que hacer: no se les muestra
    un 'nadie puede ganar' sin que el docente lo haya pedido."""
    if not is_reward_day:
        return AUTO_SKIP
    if not has_prize:
        return AUTO_NO_PRIZE
    if eligible_count <= 0:
        return AUTO_NOBODY
    return AUTO_START


class RewardTimeError(Exception):
    """Algo que no se puede hacer ahora (texto para el docente)."""


@dataclass(frozen=True)
class Contender:
    number: int
    name: str
    tickets: int


def eligible_students(students, price, absent=()):
    """Los estudiantes presentes con tickets suficientes, en orden de numero."""
    absent = set(absent)
    return sorted(
        (Contender(s.number, s.name, s.tickets) for s in students
         if s.number not in absent and s.tickets >= price),
        key=lambda c: c.number,
    )


class RewardTime:
    def __init__(self, reward, students, absent=(), rng=None):
        self.reward = reward
        self.rng = rng or random.Random()
        self.eligible = eligible_students(students, reward.price, absent)
        self._removed = set()
        self._passed = set()
        self.winner = None
        self.phase = EMPTY if not self.eligible else INTRO

    @property
    def candidates(self):
        """Quienes siguen en el sorteo."""
        out = set(self._removed) | set(self._passed)
        return [c for c in self.eligible if c.number not in out]

    def contender(self, number):
        return next((c for c in self.eligible if c.number == number), None)

    def remove(self, number):
        """Saca a un estudiante del sorteo (no quiere el premio)."""
        if self.phase != INTRO:
            raise RewardTimeError("Ya no se puede sacar a nadie del sorteo.")
        person = self.contender(number)
        if person is None:
            raise RewardTimeError(
                f"El estudiante {number} no está entre los que pueden ganarlo."
            )
        if number in self._removed:
            raise RewardTimeError(f"El estudiante {number} ya estaba fuera.")
        self._removed.add(number)
        if not self.candidates:
            self.phase = EMPTY
        return person

    def draw(self):
        """Sortea entre los que quedan. Devuelve el ganador (o None si nadie)."""
        if self.phase not in (INTRO, DRAWN):
            raise RewardTimeError("Ahora no se puede sortear.")
        if self.phase == DRAWN:
            raise RewardTimeError(
                "Ya hay un ganador: di «confirm prize» o «pass prize»."
            )
        pool = self.candidates
        if not pool:
            self.phase = EMPTY
            self.winner = None
            return None
        self.winner = self.rng.choice(pool)
        self.phase = DRAWN
        return self.winner

    def pass_prize(self):
        """El ganador no lo quiere: queda fuera y se sortea de nuevo entre el
        resto, sin costo. Devuelve el nuevo ganador (o None si no queda nadie)."""
        if self.phase != DRAWN:
            raise RewardTimeError("Primero hay que sortear el premio.")
        self._passed.add(self.winner.number)
        self.winner = None
        self.phase = INTRO
        return self.draw()

    def confirm(self):
        """El premio se entrega. Devuelve el ganador, a quien se le cobra."""
        if self.phase != DRAWN:
            raise RewardTimeError("Todavía no hay un ganador que confirmar.")
        self.phase = DELIVERED
        return self.winner

    def close(self):
        """Termina sin entregar: el premio queda para el proximo Reward time."""
        if self.phase != DELIVERED:
            self.phase = CLOSED
            self.winner = None

    @property
    def finished(self):
        return self.phase in (DELIVERED, EMPTY, CLOSED)


def spin_steps(numbers, winner, rng=None, min_steps=18,
               fast_ms=70, slow_ms=420):
    """La secuencia visual del sorteo: [(numero, milisegundos)...], que recorre
    a los candidatos cada vez mas despacio y SIEMPRE termina en el ganador.

    Con un solo candidato no hay nada que sortear: un solo paso."""
    numbers = list(numbers)
    if winner not in numbers:
        raise ValueError("El ganador debe estar entre los candidatos.")
    if len(numbers) == 1:
        return [(winner, slow_ms)]
    rng = rng or random.Random()
    count = len(numbers)
    start = rng.randrange(count)
    target = numbers.index(winner)
    steps = min_steps + ((target - start - min_steps) % count)
    sequence = []
    for step in range(steps + 1):
        position = (start + step) % count
        progress = step / steps
        delay = fast_ms + (slow_ms - fast_ms) * progress ** 2
        sequence.append((numbers[position], int(delay)))
    return sequence


GAP = 14   # espacio entre tarjetas de estudiantes en la pantalla (unidades del lienzo)


def status_text(state, winner_name, spinning):
    """La frase de abajo, segun en que momento del Reward time estamos."""
    if state.phase == EMPTY:
        return "No one can get this prize today. It stays for next time."
    if state.phase == DELIVERED:
        return f"Enjoy your prize, {winner_name}!"
    if spinning:
        return "Prize reveal…"
    if state.phase == DRAWN:
        return f"Congratulations, {winner_name}!"
    count = len(state.candidates)
    if count == 1:
        return "1 student can get this prize."
    return f"{count} students can get this prize. Who wants it?"


def grid_shape(count, width=900, height=690):
    """(columnas, ancho de cada tarjeta, alto de cada tarjeta) para 'count' estudiantes."""
    if count <= 0:
        return 1, width, 0
    cols = 1 if count <= 8 else 2 if count <= 16 else 3
    rows = -(-count // cols)
    chip_w = (width - GAP * (cols - 1)) / cols
    chip_h = min(84.0, (height - GAP * (rows - 1)) / rows)
    return cols, chip_w, chip_h


def student_grid(count, width=780.0, height=385.0, gap=GAP):
    """Las tarjetas de estudiantes de la pantalla nueva: (columnas, ancho,
    alto) de cada una. Dos columnas cuando hay mas de uno; mas columnas solo
    si la lista es larga, para que siempre quepan todos."""
    if count <= 0:
        return 1, width, 0.0
    if count == 1:
        cols = 1
    elif count <= 12:
        cols = 2
    elif count <= 24:
        cols = 3
    else:
        cols = 4
    rows = -(-count // cols)
    chip_w = (width - gap * (cols - 1)) / cols
    chip_h = max(30.0, min(66.0, (height - gap * (rows - 1)) / rows))
    return cols, chip_w, chip_h


def split_count_text(text, count):
    """('5 students', ' can get this prize. Who wants it?') si el texto
    empieza con la cantidad de elegibles; si no, ('', texto)."""
    for noun in ("students", "student"):
        head = f"{count} {noun}"
        if text.startswith(head):
            return head, text[len(head):]
    return "", text
