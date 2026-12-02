"""Edicion del plan de clase (logica pura, sin ventanas).

Cada funcion devuelve un ClassPlan nuevo: el plan recibido nunca se
modifica. Se puede editar pasando por estados con errores (por ejemplo
dos etapas con el mismo nombre); `ClassPlan.problems()` los reporta.
Los mensajes son para el docente (espanol).
"""

from dataclasses import replace

from core.class_plan import (
    MAX_NAME_LENGTH,
    MAX_STAGE_MINUTES,
    MAX_STAGES,
    TARGET_MINUTES,
    ClassPlan,
    PlanError,
    Stage,
    clean_name,
    core_minimum,
    name_key,
)


def _check_index(plan, index):
    if not isinstance(index, int) or not 0 <= index < len(plan.stages):
        raise PlanError("Esa etapa no existe.")


def _replace_stage(plan, index, stage):
    stages = list(plan.stages)
    stages[index] = stage
    return ClassPlan(tuple(stages))


def _clamp_minutes(value):
    return max(1, min(MAX_STAGE_MINUTES, int(value)))


def _flexible_minimum(minutes):
    return max(1, minutes // 2)


def _free_name(plan):
    taken = {name_key(s.name) for s in plan.stages}
    number = len(plan.stages) + 1
    while name_key(f"Stage {number}") in taken:
        number += 1
    return f"Stage {number}"


def add_stage(plan, name="", minutes=10, essential=False):
    """Agrega una etapa al final. Falla si ya hay el maximo."""
    if len(plan.stages) >= MAX_STAGES:
        raise PlanError(f"El plan ya tiene el máximo de {MAX_STAGES} etapas.")
    name = clean_name(name)[:MAX_NAME_LENGTH] or _free_name(plan)
    minutes = _clamp_minutes(minutes)
    minimum = core_minimum(minutes) if essential else _flexible_minimum(minutes)
    stage = Stage(name, minutes, bool(essential), minimum)
    return ClassPlan(plan.stages + (stage,))


def remove_stage(plan, index):
    _check_index(plan, index)
    if len(plan.stages) == 1:
        raise PlanError("El plan necesita al menos una etapa.")
    stages = plan.stages[:index] + plan.stages[index + 1:]
    return ClassPlan(stages)


def move_stage(plan, index, delta):
    """Sube (delta -1) o baja (delta 1) una etapa. En los bordes no hace nada."""
    _check_index(plan, index)
    target = index + delta
    if delta == 0 or not 0 <= target < len(plan.stages):
        return plan
    stages = list(plan.stages)
    stages[index], stages[target] = stages[target], stages[index]
    return ClassPlan(tuple(stages))


def rename_stage(plan, index, name):
    _check_index(plan, index)
    stage = plan.stages[index]
    return _replace_stage(
        plan, index, replace(stage, name=clean_name(name)[:MAX_NAME_LENGTH])
    )


def set_minutes(plan, index, minutes):
    """Cambia la duracion. Si la etapa estaba totalmente protegida (minimo
    igual a su duracion) sigue protegida; si una esencial tenia el minimo por
    defecto, el minimo por defecto sigue a la nueva duracion; si no, el minimo
    nunca supera la nueva duracion."""
    _check_index(plan, index)
    stage = plan.stages[index]
    minutes = _clamp_minutes(minutes)
    if stage.minimum >= stage.minutes:
        minimum = minutes
    elif stage.essential and stage.minimum == core_minimum(stage.minutes):
        minimum = core_minimum(minutes)
    else:
        minimum = min(stage.minimum, minutes)
    return _replace_stage(
        plan, index, replace(stage, minutes=minutes, minimum=minimum)
    )


def set_essential(plan, index, essential):
    """Marca esencial (minimo por defecto: el 70 % de su duracion) o flexible
    (queda con la mitad como minimo). El minimo se puede ajustar despues."""
    _check_index(plan, index)
    stage = plan.stages[index]
    essential = bool(essential)
    if essential == stage.essential:
        return plan
    minimum = (core_minimum(stage.minutes) if essential
               else _flexible_minimum(stage.minutes))
    return _replace_stage(
        plan, index, replace(stage, essential=essential, minimum=minimum)
    )


def set_minimum(plan, index, minimum):
    _check_index(plan, index)
    stage = plan.stages[index]
    minimum = max(1, min(stage.minutes, int(minimum)))
    return _replace_stage(plan, index, replace(stage, minimum=minimum))


def slack_minutes(plan):
    """Minutos que se podrian recuperar recortando las etapas flexibles."""
    return sum(s.minutes - s.minimum for s in plan.stages if not s.essential)


def total_text(plan, target=TARGET_MINUTES):
    """Resumen del total para mostrar bajo el editor."""
    total = plan.total_minutes
    diff = total - target
    if diff == 0:
        return f"Total: {total} min (coincide con {target})"
    if diff < 0:
        return f"Total: {total} min (faltan {-diff} para {target})"
    return f"Total: {total} min (sobran {diff} sobre {target})"