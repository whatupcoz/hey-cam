from modules.timer.timer_logic import CountdownTimer


def describe_seconds(seconds):
    """Convierte 90 en '1 min 30 s', para los mensajes de confirmación."""
    minutes, rest = divmod(seconds, 60)
    parts = []
    if minutes:
        parts.append(f"{minutes} min")
    if rest:
        parts.append(f"{rest} s")
    return " ".join(parts)


def execute_timer_command(timer_widget, command):
    """Ejecuta una acción del timer.

    Devuelve un texto de confirmación para mostrar en pantalla, o None
    si la acción no corresponde al timer.
    """
    timer = timer_widget.timer
    action = command.action

    if action == "timer.start":
        if timer.state == CountdownTimer.RUNNING:
            return "El timer ya estaba corriendo"
        timer.start()
        message = "Timer iniciado"

    elif action == "timer.pause":
        if timer.state != CountdownTimer.RUNNING:
            return "El timer no estaba corriendo"
        timer.pause()
        message = "Timer en pausa"

    elif action == "timer.resume":
        if timer.state != CountdownTimer.PAUSED:
            return "No hay un timer en pausa"
        timer.resume()
        message = "Timer reanudado"

    elif action == "timer.reset":
        timer_widget.reset()
        message = "Timer reiniciado"

    elif action == "timer.add":
        timer_widget.change_time(command.value)
        message = f"+ {describe_seconds(command.value)}"

    elif action == "timer.subtract":
        timer_widget.change_time(-command.value)
        message = f"- {describe_seconds(command.value)}"

    elif action == "timer.start_with":
        timer.set_duration(command.value)
        timer.start()
        message = f"Timer de {describe_seconds(command.value)} iniciado"

    elif action == "timer.set":
        timer.set_duration(command.value)
        message = f"Timer fijado en {describe_seconds(command.value)}"

    else:
        return None

    timer_widget.refresh()
    return message