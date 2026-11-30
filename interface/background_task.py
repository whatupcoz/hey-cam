from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot

# Mantiene vivos los trabajos hasta que su resultado llega a la interfaz
_active = set()


class _Signals(QObject):
    finished = Signal(object, object)  # resultado, error


class _Receiver(QObject):
    """Vive en el hilo de la interfaz: recibe el resultado de otro hilo y llama
    al callback aquí, donde sí es seguro tocar ventanas."""

    def __init__(self, callback):
        super().__init__()
        self._callback = callback
        self.task = None  # conserva el trabajo y sus señales hasta el final

    @Slot(object, object)
    def receive(self, result, error):
        try:
            self._callback(result, error)
        finally:
            _active.discard(self)
            self.task = None
            self.deleteLater()


class _Task(QRunnable):
    def __init__(self, function):
        super().__init__()
        self.setAutoDelete(False)  # Python decide cuándo se libera
        self._function = function
        self.signals = _Signals()

    def run(self):
        try:
            result, error = self._function(), None
        except Exception as exc:  # cualquier fallo se entrega a la interfaz
            result, error = None, exc
        self.signals.finished.emit(result, error)


def run_in_background(function, callback):
    """Ejecuta 'function' en otro hilo sin congelar la interfaz. Al terminar
    llama a callback(resultado, error) en el hilo de la interfaz; 'error' es
    None si todo salió bien. Debe llamarse desde el hilo de la interfaz."""
    receiver = _Receiver(callback)
    task = _Task(function)
    receiver.task = task
    task.signals.finished.connect(receiver.receive)
    _active.add(receiver)
    QThreadPool.globalInstance().start(task)