from datetime import datetime
from pathlib import Path

from core.settings import default_settings_path

AUTO_PREFIX = "tracker-auto-"
PERIOD_PREFIX = "tracker-period-"
DEFAULT_KEEP = 8


def backup_folder():
    """Junto a settings.json y tracker.db, en la carpeta de datos del usuario."""
    return default_settings_path().parent / "backups"


def _moment(now):
    return now if now is not None else datetime.now()


def backup_if_needed(store, folder=None, now=None, keep=DEFAULT_KEEP):
    """Copia automática: una por día de uso, y solo si hubo cambios.

    Si ya hay una copia de hoy, se reemplaza por los datos más recientes.
    Se queda con las 'keep' copias más recientes. Devuelve la ruta de la
    copia, o None si no hacía falta. Pensada para llamarse al cerrar, no al
    abrir, para no sumar tiempo al arranque.
    """
    if not store.has_changes:
        return None
    folder = Path(folder) if folder is not None else backup_folder()
    path = folder / f"{AUTO_PREFIX}{_moment(now):%Y%m%d}.db"
    store.backup_to(path)
    _prune(folder, max(1, keep))
    return path


def _prune(folder, keep):
    # Los nombres llevan la fecha, así que el orden por nombre es por fecha
    copies = sorted(folder.glob(f"{AUTO_PREFIX}*.db"))
    for old in copies[:-keep]:
        try:
            old.unlink()
        except OSError:
            pass  # si no se puede borrar una copia vieja, no pasa nada


def make_period_backup(store, folder=None, now=None):
    """Copia de fin de periodo: estas nunca se borran solas."""
    folder = Path(folder) if folder is not None else backup_folder()
    path = folder / f"{PERIOD_PREFIX}{_moment(now):%Y%m%d-%H%M%S}.db"
    store.backup_to(path)
    return path


def start_new_period(store, class_id, folder=None, now=None):
    """Guarda una copia y, SOLO si salió bien, pone los totales en cero.

    Devuelve (número del periodo nuevo, ruta de la copia). Si la copia
    falla, lanza TrackerError y no se cambia nada.
    """
    path = make_period_backup(store, folder, now)
    period = store.new_period(class_id)
    return period, path