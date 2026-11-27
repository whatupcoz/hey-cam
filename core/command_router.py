class CommandRouter:
    """Reparte cada comando validado al módulo que sabe ejecutarlo.

    El prefijo de la acción ("timer", "window", más adelante "tracker")
    decide a quién le toca. Así cada función nueva se registra sola y no
    hay que tocar el resto de la aplicación.
    """

    def __init__(self):
        self._handlers = {}

    def register(self, prefix, handler):
        """handler(command) devuelve el mensaje de confirmación, o None."""
        if prefix in self._handlers:
            raise ValueError(f"Ya hay un manejador para '{prefix}'.")
        self._handlers[prefix] = handler

    def dispatch(self, command):
        """Ejecuta el comando. Devuelve el mensaje de confirmación, o None si
        nadie sabe ejecutarlo (o el manejador no pudo)."""
        prefix = command.action.split(".", 1)[0]
        handler = self._handlers.get(prefix)
        if handler is None:
            return None
        return handler(command)