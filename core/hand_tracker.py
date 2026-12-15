"""Cuando una tarjeta vista por la camara cuenta como "mano levantada".

Logica pura (sin camara ni Qt). La camara dice, varias veces por segundo, que
numeros de tarjeta ve. Una tarjeta cuenta como mano levantada cuando se ve
sin parar durante HOLD segundos: un destello no cuenta. Despues no vuelve a
contar mientras siga a la vista; tiene que dejar de verse REARM segundos
(el estudiante baja la tarjeta) para poder contar otra vez.

Si el profesor atiende o quita al estudiante, release() lo marca como ya
contado: aunque siga mostrando la tarjeta, no vuelve a entrar a la cola.
"""

HOLD = 0.6     # segundos viendose para contar
GRACE = 0.5    # un hueco mas corto que esto no corta la vista (la camara falla un cuadro)
REARM = 2.0    # segundos sin verse para poder contar de nuevo


class _Seen:
    def __init__(self, now):
        self.start = now      # desde cuando se ve sin cortes
        self.last = now       # la ultima vez que se vio
        self.counted = False


class HandTracker:
    def __init__(self, hold=HOLD, grace=GRACE, rearm=REARM):
        self.hold = hold
        self.grace = grace
        self.rearm = rearm
        self._seen = {}

    def update(self, numbers, now):
        """Procesa una lectura de la camara. Devuelve los numeros que ACABAN
        de contar como mano levantada (en orden de numero)."""
        raised = []
        for number in sorted(set(numbers)):
            seen = self._seen.get(number)
            if seen is None:
                seen = self._seen[number] = _Seen(now)
            elif now - seen.last > self.grace:
                seen.start = now            # se perdio un rato: empieza de nuevo
            seen.last = now
            if not seen.counted and now - seen.start >= self.hold:
                seen.counted = True
                raised.append(number)
        for number in [
            n for n, seen in self._seen.items()
            if n not in numbers and now - seen.last >= self.rearm
        ]:
            del self._seen[number]
        return raised

    def release(self, number):
        """El estudiante ya fue atendido o quitado: no cuenta de nuevo hasta
        que baje la tarjeta."""
        seen = self._seen.get(number)
        if seen is not None:
            seen.counted = True

    def reset(self):
        self._seen.clear()
