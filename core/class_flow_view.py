"""Datos listos para dibujar la barra de Class Flow.

Pieza pura (sin ventanas): convierte un `Schedule` en segmentos y
textos. Todo texto que puede ver la clase esta en ingles. Los avisos
para el docente (`status_text`, `skipped_essential`) los decide mostrar
quien dibuja; por defecto no salen en la pantalla del aula.
"""

from dataclasses import dataclass

from core.class_scheduler import (
    ADJUSTED,
    AHEAD,
    CURRENT,
    DEFICIT,
    DONE,
    SKIPPED,
)

FINISHED_TITLE = "Class finished"


@dataclass(frozen=True)
class Segment:
    name: str
    status: str       # done, current, pending, skipped
    weight: int       # segundos originales: el ancho no cambia al ajustar
    essential: bool
    fill: float       # 0.0 a 1.0, cuanto esta llena


@dataclass(frozen=True)
class BarView:
    segments: tuple
    title: str             # nombre de la etapa actual
    clock: str             # tiempo que queda ("15:00") o "+2:00" si se paso
    over: bool             # la etapa actual ya se paso de su tiempo
    paused: bool
    finished: bool
    state: str             # on_track, adjusted, ahead, deficit
    status_text: str       # aviso para el docente; "" si no hay
    skipped_essential: tuple  # nombres de etapas esenciales saltadas


def format_clock(seconds):
    """Segundos como m:ss, o h:mm:ss desde la hora."""
    seconds = max(0, int(seconds))
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def _fill(info, schedule):
    if info.status == DONE:
        return 1.0
    if info.status == CURRENT:
        if info.allotted <= 0:
            return 1.0
        return max(0.0, min(1.0, schedule.spent / info.allotted))
    return 0.0


def _status_text(schedule):
    if schedule.finished:
        return ""
    if schedule.state == DEFICIT:
        short = (schedule.projected_overrun + 59) // 60
        return f"{short} min short"
    if schedule.state == ADJUSTED:
        return "Time adjusted"
    if schedule.state == AHEAD:
        early = schedule.spare // 60
        return f"{early} min ahead" if early >= 1 else "Ahead"
    return ""


def build_bar_view(schedule, paused=False):
    segments = tuple(
        Segment(info.name, info.status, info.original, info.essential,
                _fill(info, schedule))
        for info in schedule.stages
    )
    skipped = tuple(
        info.name for info in schedule.stages
        if info.status == SKIPPED and info.essential
    )
    if schedule.finished:
        return BarView(segments, FINISHED_TITLE, "", False, False, True,
                       schedule.state, "", skipped)

    current = schedule.stages[schedule.current_index]
    over = schedule.overrun > 0
    clock = ("+" + format_clock(schedule.overrun)) if over else format_clock(
        schedule.current_remaining)
    return BarView(segments, current.name, clock, over, bool(paused), False,
                   schedule.state, _status_text(schedule), skipped)

# Barra de muestra para la ayuda rápida cuando todavía no hay clase en marcha:
# (nombre, minutos). La clase "empieza" en Objectives, sin haber comenzado.
PREVIEW_STAGES = (
    ("Objectives", 10), ("Warm-up", 8), ("Input", 12),
    ("Practice", 12), ("Production", 10), ("Wrap-up", 5),
)


def preview_view():
    """La barra tal como se vería al empezar una clase, en su primera etapa."""
    segments = tuple(
        Segment(name, "current" if i == 0 else "pending", minutes * 60,
                False, 0.12 if i == 0 else 0.0)
        for i, (name, minutes) in enumerate(PREVIEW_STAGES)
    )
    return BarView(segments, PREVIEW_STAGES[0][0], format_clock(8 * 60 + 46),
                   False, False, False, "on_track", "", ())
