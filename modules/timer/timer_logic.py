import time


class CountdownTimer:
    """Cuenta regresiva basada en un reloj monotónico.

    No depende de la interfaz: solo calcula cuánto tiempo falta.
    """

    IDLE = "idle"          # listo, todavía no ha empezado
    RUNNING = "running"    # contando
    PAUSED = "paused"      # en pausa
    FINISHED = "finished"  # llegó a cero

    def __init__(self, duration=300, clock=time.monotonic):
        # 'clock' se puede reemplazar en las pruebas por un reloj falso
        self._clock = clock
        self._duration = self._validate(duration)
        self._remaining = self._duration  # segundos que faltan (si no está corriendo)
        self._end_time = None             # hora exacta de término (si está corriendo)
        self._state = self.IDLE

    @staticmethod
    def _validate(seconds):
        seconds = float(seconds)
        if seconds <= 0:
            raise ValueError("La duración debe ser mayor que cero.")
        return seconds

    def _update(self):
        # Si ya pasó la hora de término, el timer terminó
        if self._state == self.RUNNING and self._clock() >= self._end_time:
            self._remaining = 0.0
            self._end_time = None
            self._state = self.FINISHED

    @property
    def state(self):
        self._update()
        return self._state

    @property
    def duration(self):
        return self._duration

    def remaining(self):
        """Segundos que faltan, calculados con el reloj monotónico."""
        self._update()
        if self._state == self.RUNNING:
            return max(0.0, self._end_time - self._clock())
        return self._remaining

    def set_duration(self, seconds):
        """Define una nueva duración y deja el timer listo (sin iniciar)."""
        self._duration = self._validate(seconds)
        self.reset()

    def start(self):
        self._update()
        if self._state == self.PAUSED:
            self.resume()
        elif self._state in (self.IDLE, self.FINISHED):
            self._remaining = self._duration
            self._end_time = self._clock() + self._remaining
            self._state = self.RUNNING

    def pause(self):
        self._update()
        if self._state == self.RUNNING:
            self._remaining = max(0.0, self._end_time - self._clock())
            self._end_time = None
            self._state = self.PAUSED

    def resume(self):
        self._update()
        if self._state == self.PAUSED:
            self._end_time = self._clock() + self._remaining
            self._state = self.RUNNING

    def reset(self):
        self._remaining = self._duration
        self._end_time = None
        self._state = self.IDLE

    def add_time(self, seconds):
        self._update()
        if self._state == self.RUNNING:
            self._end_time += seconds
        else:
            self._remaining += seconds
            if self._state == self.FINISHED and self._remaining > 0:
                self._state = self.PAUSED  # sumaron tiempo: queda listo para reanudar

    def subtract_time(self, seconds):
        self._update()
        if self._state == self.RUNNING:
            self._end_time -= seconds
        else:
            self._remaining = max(0.0, self._remaining - seconds)
            if self._remaining == 0.0 and self._state == self.PAUSED:
                self._state = self.FINISHED
        self._update()