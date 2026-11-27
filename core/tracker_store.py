import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from core.settings import default_settings_path

KINDS = ("tickets", "freezes")
MAX_AMOUNT = 10
MAX_NAME_LENGTH = 40
SCHEMA_VERSION = 1


class TrackerError(Exception):
    """Error del seguimiento de estudiantes, con un mensaje legible."""


@dataclass(frozen=True)
class ClassInfo:
    id: int
    name: str
    period: int


@dataclass(frozen=True)
class StudentRow:
    number: int
    name: str
    tickets: int
    freezes: int


@dataclass(frozen=True)
class ActionResult:
    number: int
    name: str
    kind: str
    requested: int
    applied: int  # lo que realmente cambió (puede ser menos si llegó a cero)
    total: int    # total actual de ese contador
    event_id: int  # 0 si no se registró nada


def default_tracker_path():
    """Junto a settings.json, en la carpeta de datos del usuario."""
    return default_settings_path().parent / "tracker.db"


def _now():
    return datetime.now().isoformat(timespec="seconds")


def _clean(name):
    return " ".join(str(name).split())[:MAX_NAME_LENGTH]


class TrackerStore:
    """Estudiantes, tickets y congelamientos de español, guardados en SQLite.

    Cada cambio se guarda como un evento, por eso se puede deshacer en
    orden y queda un historial. Debe usarse desde un solo hilo (el de la
    interfaz).
    """

    def __init__(self, path=None):
        if path == ":memory:":
            target = ":memory:"
        else:
            target = Path(path) if path is not None else default_tracker_path()
        self._db = None
        try:
            if isinstance(target, Path):
                target.parent.mkdir(parents=True, exist_ok=True)
            self._db = sqlite3.connect(str(target))
            self._db.row_factory = sqlite3.Row
            self._db.execute("PRAGMA foreign_keys = ON")
            self._create_schema()
        except (sqlite3.Error, OSError) as error:
            self._close_quietly()  # que no quede el archivo bloqueado
            raise TrackerError(
                f"No se pudo abrir el archivo de seguimiento: {error}"
            ) from error
        except TrackerError:
            self._close_quietly()
            raise

    def _close_quietly(self):
        if self._db is not None:
            try:
                self._db.close()
            except sqlite3.Error:
                pass
            self._db = None

    def _create_schema(self):
        version = self._db.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            raise TrackerError(
                "Este archivo lo creó una versión más nueva de Hey Cam."
            )
        self._db.executescript(
            """
            CREATE TABLE IF NOT EXISTS meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS classes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                period INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                class_id INTEGER NOT NULL REFERENCES classes(id),
                number INTEGER NOT NULL,
                name TEXT NOT NULL,
                active INTEGER NOT NULL DEFAULT 1,
                UNIQUE (class_id, number)
            );
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                class_id INTEGER NOT NULL REFERENCES classes(id),
                student_id INTEGER NOT NULL REFERENCES students(id),
                period INTEGER NOT NULL,
                kind TEXT NOT NULL,
                delta INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                undone INTEGER NOT NULL DEFAULT 0
            );
            """
        )
        self._db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    def close(self):
        self._db.close()

    @property
    def has_changes(self):
        """True si algo se agregó, cambió o quitó desde que se abrió el archivo."""
        return self._db.total_changes > 0

    # ---------- grupos ----------

    def add_class(self, name):
        name = _clean(name)
        if not name:
            raise TrackerError("El nombre del grupo no puede estar vacío.")
        with self._db:
            cursor = self._db.execute(
                "INSERT INTO classes (name, created_at) VALUES (?, ?)",
                (name, _now()),
            )
        return cursor.lastrowid

    def classes(self):
        rows = self._db.execute(
            "SELECT id, name, period FROM classes ORDER BY id"
        ).fetchall()
        return [ClassInfo(r["id"], r["name"], r["period"]) for r in rows]

    def _class(self, class_id):
        row = self._db.execute(
            "SELECT id, name, period FROM classes WHERE id = ?", (class_id,)
        ).fetchone()
        if row is None:
            raise TrackerError("Ese grupo no existe.")
        return ClassInfo(row["id"], row["name"], row["period"])

    def set_active_class(self, class_id):
        self._class(class_id)
        with self._db:
            self._db.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES ('active_class', ?)",
                (str(class_id),),
            )

    def active_class_id(self):
        """El grupo activo; si no hay uno guardado, el primero. None si no hay grupos."""
        classes = self.classes()
        row = self._db.execute(
            "SELECT value FROM meta WHERE key = 'active_class'"
        ).fetchone()
        if row is not None:
            saved = int(row["value"])
            if any(c.id == saved for c in classes):
                return saved
        return classes[0].id if classes else None

    def new_period(self, class_id):
        """Empieza un periodo nuevo: los totales vuelven a cero, el historial se queda."""
        info = self._class(class_id)
        with self._db:
            self._db.execute(
                "UPDATE classes SET period = period + 1 WHERE id = ?", (class_id,)
            )
        return info.period + 1

    # ---------- estudiantes ----------

    def add_students(self, class_id, names):
        """Agrega estudiantes con números consecutivos. Ignora líneas vacías.

        Los números nunca se reutilizan, aunque se quite a alguien.
        Devuelve cuántos se agregaron.
        """
        self._class(class_id)
        cleaned = [n for n in (_clean(n) for n in names) if n]
        with self._db:
            last = self._db.execute(
                "SELECT COALESCE(MAX(number), 0) AS last FROM students "
                "WHERE class_id = ?",
                (class_id,),
            ).fetchone()["last"]
            for name in cleaned:
                last += 1
                self._db.execute(
                    "INSERT INTO students (class_id, number, name) VALUES (?, ?, ?)",
                    (class_id, last, name),
                )
        return len(cleaned)

    def _student(self, class_id, number):
        row = self._db.execute(
            "SELECT id, name FROM students "
            "WHERE class_id = ? AND number = ? AND active = 1",
            (class_id, number),
        ).fetchone()
        if row is None:
            raise TrackerError(f"No hay un estudiante con el número {number}.")
        return row

    def rename_student(self, class_id, number, new_name):
        student = self._student(class_id, number)
        name = _clean(new_name)
        if not name:
            raise TrackerError("El nombre no puede estar vacío.")
        with self._db:
            self._db.execute(
                "UPDATE students SET name = ? WHERE id = ?", (name, student["id"])
            )

    def remove_student(self, class_id, number):
        """Lo quita de la lista; su historial se conserva."""
        student = self._student(class_id, number)
        with self._db:
            self._db.execute(
                "UPDATE students SET active = 0 WHERE id = ?", (student["id"],)
            )

    def students(self, class_id):
        period = self._class(class_id).period
        rows = self._db.execute(
            """
            SELECT s.number, s.name,
                COALESCE(SUM(CASE WHEN e.kind = 'tickets' THEN e.delta END), 0)
                    AS tickets,
                COALESCE(SUM(CASE WHEN e.kind = 'freezes' THEN e.delta END), 0)
                    AS freezes
            FROM students s
            LEFT JOIN events e
                ON e.student_id = s.id AND e.undone = 0 AND e.period = ?
            WHERE s.class_id = ? AND s.active = 1
            GROUP BY s.id
            ORDER BY s.number
            """,
            (period, class_id),
        ).fetchall()
        return [
            StudentRow(r["number"], r["name"], r["tickets"], r["freezes"])
            for r in rows
        ]

    # ---------- tickets y congelamientos ----------

    def _total(self, student_id, period, kind):
        return self._db.execute(
            "SELECT COALESCE(SUM(delta), 0) AS total FROM events "
            "WHERE student_id = ? AND period = ? AND kind = ? AND undone = 0",
            (student_id, period, kind),
        ).fetchone()["total"]

    def give(self, class_id, number, kind, amount):
        """Suma (o resta, con un número negativo) tickets o congelamientos.

        Un contador nunca baja de cero: si se pide restar más de lo que hay,
        solo se resta lo que hay. El resultado dice cuánto cambió de verdad.
        """
        if kind not in KINDS:
            raise TrackerError("Tipo desconocido: debe ser tickets o freezes.")
        if (
            not isinstance(amount, int)
            or isinstance(amount, bool)
            or amount == 0
            or abs(amount) > MAX_AMOUNT
        ):
            raise TrackerError(f"La cantidad debe estar entre 1 y {MAX_AMOUNT}.")

        period = self._class(class_id).period
        student = self._student(class_id, number)
        current = self._total(student["id"], period, kind)
        applied = max(amount, -current)  # nunca por debajo de cero

        if applied == 0:
            return ActionResult(number, student["name"], kind, amount, 0, current, 0)

        with self._db:
            cursor = self._db.execute(
                "INSERT INTO events "
                "(class_id, student_id, period, kind, delta, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (class_id, student["id"], period, kind, applied, _now()),
            )
        return ActionResult(
            number, student["name"], kind, amount, applied,
            current + applied, cursor.lastrowid,
        )

    def _latest(self, class_id):
        period = self._class(class_id).period
        row = self._db.execute(
            """
            SELECT e.id, e.student_id, e.kind, e.delta, s.number, s.name
            FROM events e JOIN students s ON s.id = e.student_id
            WHERE e.class_id = ? AND e.period = ? AND e.undone = 0
            ORDER BY e.id DESC LIMIT 1
            """,
            (class_id, period),
        ).fetchone()
        return period, row

    def last_event(self, class_id):
        """La última acción vigente (para mostrarla en el widget), o None."""
        period, row = self._latest(class_id)
        if row is None:
            return None
        total = self._total(row["student_id"], period, row["kind"])
        return ActionResult(
            row["number"], row["name"], row["kind"],
            row["delta"], row["delta"], total, row["id"],
        )

    def undo(self, class_id):
        """Deshace la última acción vigente. Devuelve lo que se deshizo, o None."""
        period, row = self._latest(class_id)
        if row is None:
            return None
        with self._db:
            self._db.execute("UPDATE events SET undone = 1 WHERE id = ?", (row["id"],))
        total = self._total(row["student_id"], period, row["kind"])
        return ActionResult(
            row["number"], row["name"], row["kind"],
            -row["delta"], -row["delta"], total, row["id"],
        )

    # ---------- respaldo ----------

    def backup_to(self, path):
        """Guarda una copia completa de los datos en otro archivo."""
        target = Path(path)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            copy = sqlite3.connect(str(target))
            try:
                self._db.backup(copy)
            finally:
                copy.close()
        except (sqlite3.Error, OSError) as error:
            raise TrackerError(f"No se pudo guardar el respaldo: {error}") from error