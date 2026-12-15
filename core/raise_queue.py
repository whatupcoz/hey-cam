"""Hands Up: la cola de estudiantes que levantaron la mano (sin Qt).

Guarda el ORDEN en que levantaron la mano, por numero de estudiante (el del
Leaderboard). No sabe de pantallas ni de camaras: la voz, un clic en el panel
o, mas adelante, la camara le avisan "el estudiante N levanto la mano".

Reglas:
- Quien ya esta en la cola y vuelve a levantar la mano conserva su lugar.
- "next" atiende al primero: sale de la cola.
- Solo se sale de la cola atendiendo, quitando a mano o vaciandola.
"""

COMPACT_LIMIT = 2   # personajes que se ven a la vez en la vista compacta


class RaiseQueue:
    def __init__(self):
        self._order = []

    def add(self, number):
        """Pone al estudiante al final. False si ya estaba (conserva su lugar)."""
        number = int(number)
        if number in self._order:
            return False
        self._order.append(number)
        return True

    def remove(self, number):
        """Saca a un estudiante de la cola. False si no estaba."""
        number = int(number)
        if number not in self._order:
            return False
        self._order.remove(number)
        return True

    def next(self):
        """Atiende al primero: lo saca y lo devuelve (None si no hay nadie)."""
        return self._order.pop(0) if self._order else None

    def clear(self):
        """Vacia la cola. Devuelve cuantos estaban esperando."""
        count = len(self._order)
        self._order.clear()
        return count

    def numbers(self):
        """Los numeros en orden de llegada (una copia)."""
        return list(self._order)

    def first(self):
        return self._order[0] if self._order else None

    def position(self, number):
        """Lugar en la cola (1 es el primero); 0 si no esta."""
        try:
            return self._order.index(int(number)) + 1
        except ValueError:
            return 0

    def view(self, limit=COMPACT_LIMIT):
        """Lo que muestra la vista compacta: (los primeros 'limit', cuantos mas)."""
        return self._order[:limit], max(0, len(self._order) - limit)

    def drop_missing(self, valid_numbers):
        """Saca a quienes ya no estan en el grupo (por ejemplo, al cambiar de
        grupo). Devuelve cuantos salieron."""
        valid = set(valid_numbers)
        kept = [n for n in self._order if n in valid]
        removed = len(self._order) - len(kept)
        self._order = kept
        return removed

    def __len__(self):
        return len(self._order)

    def __contains__(self, number):
        return number in self._order
