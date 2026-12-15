import json
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from core.course import (
    DEFAULT_REWARD_EVERY,
    clamp_every,
    clamp_lesson,
)
from core.grouping import LEVELS, NONE
from core.rewards import (
    Reward,
    RewardError,
    clean_name as clean_reward_name,
    clean_price,
    clean_quantity,
)
from core.settings import default_settings_path

KINDS = ("tickets", "freezes")
MAX_AMOUNT = 10
MAX_NAME_LENGTH = 40
SCHEMA_VERSION = 4
KEEP = object()   # 'no cambiar' en update_reward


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


def _today():
    return date.today().isoformat()


def _clean(name):
    return " ".join(str(name).split())[:MAX_NAME_LENGTH]


class TrackerStore:
    """Estudiantes, tickets, congelamientos de español, niveles y grupos,
    guardados en SQLite.

    Cada cambio de tickets se guarda como un evento, por eso se puede deshacer
    en orden y queda un historial. Los niveles de los estudiantes viven en su
    propia tabla y NO forman parte de StudentRow: solo se leen cuando se piden
    expresamente, para que no se filtren a ventanas que ven los estudiantes.
    Debe usarse desde un solo hilo (el de la interfaz).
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
        # Los archivos de versiones anteriores se actualizan solos: las tablas
        # que ya existen no se tocan y solo se crean las que faltan.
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
            CREATE TABLE IF NOT EXISTS hand_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                class_id INTEGER NOT NULL REFERENCES classes(id),
                student_id INTEGER NOT NULL REFERENCES students(id),
                kind TEXT NOT NULL,
                created_at TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'manual'
            );
            CREATE TABLE IF NOT EXISTS class_starts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                class_id INTEGER NOT NULL REFERENCES classes(id),
                started_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS levels (
                student_id INTEGER PRIMARY KEY REFERENCES students(id),
                level TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS absences (
                class_id INTEGER NOT NULL REFERENCES classes(id),
                day TEXT NOT NULL,
                student_id INTEGER NOT NULL REFERENCES students(id),
                PRIMARY KEY (class_id, day, student_id)
            );
            CREATE TABLE IF NOT EXISTS groupings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                class_id INTEGER NOT NULL REFERENCES classes(id),
                period INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS grouping_members (
                grouping_id INTEGER NOT NULL REFERENCES groupings(id),
                group_index INTEGER NOT NULL,
                student_id INTEGER NOT NULL REFERENCES students(id),
                PRIMARY KEY (grouping_id, student_id)
            );
            CREATE TABLE IF NOT EXISTS rewards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                price INTEGER NOT NULL,
                image TEXT NOT NULL DEFAULT '',
                position INTEGER NOT NULL DEFAULT 0,
                quantity INTEGER
            );
            CREATE TABLE IF NOT EXISTS class_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                class_id INTEGER NOT NULL REFERENCES classes(id),
                day TEXT NOT NULL,
                saved_at TEXT NOT NULL,
                record TEXT NOT NULL
            );
            """
        )
        # Versión 4: cantidad disponible por premio (NULL = sin límite)
        columns = [r["name"] for r in self._db.execute("PRAGMA table_info(rewards)")]
        if "quantity" not in columns:
            self._db.execute("ALTER TABLE rewards ADD COLUMN quantity INTEGER")
        # Grupos eliminados: se esconden, su historial se conserva
        class_columns = [r["name"] for r in self._db.execute("PRAGMA table_info(classes)")]
        if "archived" not in class_columns:
            self._db.execute(
                "ALTER TABLE classes ADD COLUMN archived INTEGER NOT NULL DEFAULT 0"
            )
        # Hands Up: de donde vino cada mano ('camera' o 'manual')
        hand_columns = [r["name"] for r in self._db.execute("PRAGMA table_info(hand_events)")]
        if "source" not in hand_columns:
            self._db.execute(
                "ALTER TABLE hand_events ADD COLUMN source TEXT NOT NULL DEFAULT 'manual'"
            )
        self._db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    # ---------- Hands Up: quien levanto la mano y a quien se atendio ----------

    HAND_KINDS = ("raised", "attended")

    def log_hand_event(self, class_id, number, kind, source="manual"):
        """Guarda que un estudiante levanto la mano ('raised') o que se le dio
        la palabra ('attended'), y si la mano vino de la 'camera' o fue
        'manual'. Solo hechos; nada de esto cambia tickets."""
        if kind not in self.HAND_KINDS:
            raise TrackerError(f"Unknown hand event: {kind}")
        if source not in ("camera", "manual"):
            raise TrackerError(f"Unknown hand source: {source}")
        student = self._student(class_id, number)
        with self._db:
            self._db.execute(
                "INSERT INTO hand_events (class_id, student_id, kind, created_at, source) "
                "VALUES (?, ?, ?, ?, ?)",
                (class_id, student["id"], kind, _now(), source),
            )

    def undo_hand_raise(self, class_id, number):
        """Borra la ultima mano levantada de un estudiante (por ejemplo, el
        profesor lo quito de la cola porque fue un error). True si borro una."""
        student = self._student(class_id, number)
        with self._db:
            row = self._db.execute(
                "SELECT id FROM hand_events WHERE class_id = ? AND student_id = ? "
                "AND kind = 'raised' ORDER BY id DESC LIMIT 1",
                (class_id, student["id"]),
            ).fetchone()
            if row is None:
                return False
            self._db.execute("DELETE FROM hand_events WHERE id = ?", (row["id"],))
            return True

    def mark_class_start(self, class_id):
        """Anota el momento en que empezo una clase (Class Flow) del grupo."""
        with self._db:
            self._db.execute(
                "INSERT INTO class_starts (class_id, started_at) VALUES (?, ?)",
                (class_id, _now()),
            )

    def last_class_start(self, class_id, day=None):
        """Cuando empezo la ultima clase del grupo (opcional: de ese dia), o None."""
        query = "SELECT MAX(started_at) AS t FROM class_starts WHERE class_id = ?"
        args = [class_id]
        if day is not None:
            query += " AND substr(started_at, 1, 10) = ?"
            args.append(day)
        row = self._db.execute(query, args).fetchone()
        return row["t"] if row else None

    def hand_event_counts(self, class_id, day=None, since=None):
        """{numero: {'raised': n, 'attended': n, 'camera': n}} de un grupo
        ('camera' = cuantas de las manos vinieron de la camara); con `day`
        (AAAA-MM-DD) solo los de ese dia."""
        query = (
            "SELECT s.number AS number, h.kind AS kind, COUNT(*) AS total, "
            "SUM(CASE WHEN h.source = 'camera' THEN 1 ELSE 0 END) AS camera "
            "FROM hand_events h JOIN students s ON s.id = h.student_id "
            "WHERE h.class_id = ?"
        )
        args = [class_id]
        if day is not None:
            query += " AND substr(h.created_at, 1, 10) = ?"
            args.append(day)
        if since is not None:
            query += " AND h.created_at >= ?"
            args.append(since)
        query += " GROUP BY s.number, h.kind"
        counts = {}
        for row in self._db.execute(query, args):
            entry = counts.setdefault(
                row["number"], {"raised": 0, "attended": 0, "camera": 0}
            )
            entry[row["kind"]] = row["total"]
            if row["kind"] == "raised":
                entry["camera"] = row["camera"] or 0
        return counts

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
            raise TrackerError("The group name cannot be empty.")
        with self._db:
            cursor = self._db.execute(
                "INSERT INTO classes (name, created_at) VALUES (?, ?)",
                (name, _now()),
            )
        return cursor.lastrowid

    def classes(self):
        rows = self._db.execute(
            "SELECT id, name, period FROM classes WHERE archived = 0 ORDER BY id"
        ).fetchall()
        return [ClassInfo(r["id"], r["name"], r["period"]) for r in rows]

    def rename_class(self, class_id, new_name):
        self._class(class_id)
        name = _clean(new_name)
        if not name:
            raise TrackerError("The group name cannot be empty.")
        with self._db:
            self._db.execute(
                "UPDATE classes SET name = ? WHERE id = ?", (name, class_id)
            )

    def delete_class(self, class_id):
        """Quita el grupo de la lista. Su historial queda guardado en el
        archivo, pero ya no se ve. El ultimo grupo no se puede quitar."""
        self._class(class_id)
        if len(self.classes()) <= 1:
            raise TrackerError("You need at least one group.")
        with self._db:
            self._db.execute(
                "UPDATE classes SET archived = 1 WHERE id = ?", (class_id,)
            )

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
            raise TrackerError(f"There is no student number {number}.")
        return row

    def rename_student(self, class_id, number, new_name):
        student = self._student(class_id, number)
        name = _clean(new_name)
        if not name:
            raise TrackerError("The name cannot be empty.")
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

    def spend_tickets(self, class_id, number, amount):
        """Cobra el precio de un premio: resta 'amount' tickets al estudiante.

        A diferencia de give(), no tiene el tope de 10 (un premio puede costar
        mas) y NO resta a medias: si no le alcanzan los tickets, no cobra nada.
        Queda como un evento mas, asi que 'undo' lo puede deshacer.
        """
        if not isinstance(amount, int) or isinstance(amount, bool) or amount < 1:
            raise TrackerError("El precio debe ser de al menos 1 ticket.")
        period = self._class(class_id).period
        student = self._student(class_id, number)
        current = self._total(student["id"], period, "tickets")
        if current < amount:
            raise TrackerError(
                f"{student['name']} tiene {current} tickets y el premio cuesta {amount}."
            )
        with self._db:
            cursor = self._db.execute(
                "INSERT INTO events "
                "(class_id, student_id, period, kind, delta, created_at) "
                "VALUES (?, ?, ?, 'tickets', ?, ?)",
                (class_id, student["id"], period, -amount, _now()),
            )
        return ActionResult(
            number, student["name"], "tickets", -amount, -amount,
            current - amount, cursor.lastrowid,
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

    # ---------- niveles (información privada del profesor) ----------

    def set_level(self, class_id, number, level):
        """Guarda el nivel de un estudiante. 'none' borra el nivel guardado."""
        if level not in LEVELS:
            raise TrackerError("Nivel desconocido.")
        student = self._student(class_id, number)
        with self._db:
            if level == NONE:
                self._db.execute(
                    "DELETE FROM levels WHERE student_id = ?", (student["id"],)
                )
            else:
                self._db.execute(
                    "INSERT OR REPLACE INTO levels (student_id, level) VALUES (?, ?)",
                    (student["id"], level),
                )

    def levels(self, class_id):
        """{número: nivel} de los estudiantes activos. Sin nivel guardado -> 'none'."""
        self._class(class_id)
        rows = self._db.execute(
            """
            SELECT s.number, COALESCE(l.level, ?) AS level
            FROM students s LEFT JOIN levels l ON l.student_id = s.id
            WHERE s.class_id = ? AND s.active = 1
            ORDER BY s.number
            """,
            (NONE, class_id),
        ).fetchall()
        return {r["number"]: r["level"] for r in rows}

    # ---------- asistencia ----------

    def set_absent(self, class_id, numbers, day=None):
        """Guarda quiénes faltan ese día; reemplaza la lista anterior de ese día."""
        day = day or _today()
        ids = [self._student(class_id, n)["id"] for n in sorted(set(numbers))]
        with self._db:
            self._db.execute(
                "DELETE FROM absences WHERE class_id = ? AND day = ?", (class_id, day)
            )
            for student_id in ids:
                self._db.execute(
                    "INSERT INTO absences (class_id, day, student_id) VALUES (?, ?, ?)",
                    (class_id, day, student_id),
                )

    def absent_numbers(self, class_id, day=None):
        day = day or _today()
        self._class(class_id)
        rows = self._db.execute(
            """
            SELECT s.number FROM absences a JOIN students s ON s.id = a.student_id
            WHERE a.class_id = ? AND a.day = ? AND s.active = 1
            ORDER BY s.number
            """,
            (class_id, day),
        ).fetchall()
        return [r["number"] for r in rows]

    def present_levels(self, class_id, day=None):
        """Niveles solo de quienes están presentes ese día, para armar grupos."""
        absent = set(self.absent_numbers(class_id, day))
        return {
            number: level
            for number, level in self.levels(class_id).items()
            if number not in absent
        }

    # ---------- grupos confirmados ----------

    def save_grouping(self, class_id, groups):
        """Guarda un reparto confirmado: una lista de grupos, cada uno con los
        números de sus estudiantes. Devuelve el id del reparto."""
        period = self._class(class_id).period
        flat = [number for group in groups for number in group]
        if not groups or any(not group for group in groups):
            raise TrackerError("El reparto no puede tener grupos vacíos.")
        if len(set(flat)) != len(flat):
            raise TrackerError("Un estudiante no puede estar en dos grupos.")
        ids = {number: self._student(class_id, number)["id"] for number in flat}

        with self._db:
            cursor = self._db.execute(
                "INSERT INTO groupings (class_id, period, created_at) VALUES (?, ?, ?)",
                (class_id, period, _now()),
            )
            grouping_id = cursor.lastrowid
            for index, group in enumerate(groups):
                for number in group:
                    self._db.execute(
                        "INSERT INTO grouping_members "
                        "(grouping_id, group_index, student_id) VALUES (?, ?, ?)",
                        (grouping_id, index, ids[number]),
                    )
        return grouping_id

    def grouping_history(self, class_id, limit=12):
        """Los últimos repartos confirmados del periodo actual, del más antiguo
        al más reciente. Cada uno es una lista de grupos con números."""
        period = self._class(class_id).period
        rows = self._db.execute(
            """
            SELECT g.id AS grouping_id, m.group_index, s.number
            FROM groupings g
            JOIN grouping_members m ON m.grouping_id = g.id
            JOIN students s ON s.id = m.student_id
            WHERE g.id IN (
                SELECT id FROM groupings
                WHERE class_id = ? AND period = ?
                ORDER BY id DESC LIMIT ?
            )
            ORDER BY g.id, m.group_index, s.number
            """,
            (class_id, period, limit),
        ).fetchall()

        arrangements = {}
        for row in rows:
            groups = arrangements.setdefault(row["grouping_id"], {})
            groups.setdefault(row["group_index"], []).append(row["number"])
        return [
            [members for _, members in sorted(groups.items())]
            for _, groups in sorted(arrangements.items())
        ]

    # ---------- plan y sesiones de Class Flow ----------

    def save_class_plan(self, plan_data):
        """Guarda el plan de clase reutilizable (datos simples, como los de
        ClassPlan.to_dict). Reemplaza el anterior."""
        text = json.dumps(plan_data, ensure_ascii=False)
        with self._db:
            self._db.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES ('class_plan', ?)",
                (text,),
            )

    def load_class_plan(self):
        """El plan guardado, o None si no hay o el dato esta danado."""
        row = self._db.execute(
            "SELECT value FROM meta WHERE key = 'class_plan'"
        ).fetchone()
        if row is None:
            return None
        try:
            return json.loads(row["value"])
        except ValueError:
            return None

    # ---------- numero de clase del curso ----------

    def _meta_int(self, key, default):
        row = self._db.execute(
            "SELECT value FROM meta WHERE key = ?", (key,)
        ).fetchone()
        if row is None:
            return default
        try:
            return int(row["value"])
        except ValueError:
            return default

    def _set_meta(self, key, value):
        with self._db:
            self._db.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
                (key, str(value)),
            )

    def lesson(self, class_id):
        """El numero de clase del curso (1 a 18) en el que va el grupo."""
        self._class(class_id)
        return clamp_lesson(self._meta_int(f"lesson_{class_id}", 1))

    def set_lesson(self, class_id, number):
        self._class(class_id)
        self._set_meta(f"lesson_{class_id}", clamp_lesson(number))

    def set_taught(self, class_id, lesson):
        """Anota que hoy se dio esta clase del curso (al empezar Class Flow)."""
        self._class(class_id)
        self._set_meta(f"taught_{class_id}", f"{clamp_lesson(lesson)}|{_today()}")

    def reward_lesson(self, class_id):
        """La clase del curso para saber si toca Reward time: la que se dio
        hoy (al terminar la clase el selector ya subio a la siguiente); si hoy
        no se dio ninguna, la que marca el selector."""
        self._class(class_id)
        row = self._db.execute(
            "SELECT value FROM meta WHERE key = ?", (f"taught_{class_id}",)
        ).fetchone()
        if row is not None:
            number, _, day = row["value"].partition("|")
            if day == _today():
                return clamp_lesson(number)
        return self.lesson(class_id)

    def reward_every(self):
        """Cada cuantas clases hay Reward time (vale para todos los grupos)."""
        return clamp_every(self._meta_int("reward_every", DEFAULT_REWARD_EVERY))

    def set_reward_every(self, every):
        self._set_meta("reward_every", clamp_every(every))

    # ---------- premios del Reward time ----------

    def _reward_row(self, row):
        return Reward(
            row["id"], row["name"], row["price"], row["image"], row["quantity"]
        )

    def rewards(self):
        """Todos los premios, en el orden en que se agregaron."""
        rows = self._db.execute(
            "SELECT id, name, price, image, quantity FROM rewards ORDER BY position, id"
        ).fetchall()
        return [self._reward_row(r) for r in rows]

    def reward(self, reward_id):
        row = self._db.execute(
            "SELECT id, name, price, image, quantity FROM rewards WHERE id = ?", (reward_id,)
        ).fetchone()
        if row is None:
            raise TrackerError("Ese premio no existe.")
        return self._reward_row(row)

    def add_reward(self, name, price, image="", quantity=None):
        name = clean_reward_name(name)
        if not name:
            raise TrackerError("El premio necesita un nombre.")
        try:
            price = clean_price(price)
            quantity = clean_quantity(quantity)
        except RewardError as error:
            raise TrackerError(str(error)) from error
        with self._db:
            cursor = self._db.execute(
                "INSERT INTO rewards (name, price, image, position, quantity) VALUES "
                "(?, ?, ?, COALESCE((SELECT MAX(position) FROM rewards), 0) + 1, ?)",
                (name, price, image or "", quantity),
            )
        return cursor.lastrowid

    def update_reward(self, reward_id, name, price, image=None, quantity=KEEP):
        """Cambia un premio. Con image=None la imagen se queda como estaba y
        con quantity=KEEP (lo normal) la cantidad tampoco cambia; None = sin límite."""
        current = self.reward(reward_id)
        name = clean_reward_name(name)
        if not name:
            raise TrackerError("El premio necesita un nombre.")
        try:
            price = clean_price(price)
            quantity = current.quantity if quantity is KEEP else clean_quantity(quantity)
        except RewardError as error:
            raise TrackerError(str(error)) from error
        with self._db:
            self._db.execute(
                "UPDATE rewards SET name = ?, price = ?, image = ?, quantity = ? "
                "WHERE id = ?",
                (
                    name, price, current.image if image is None else image,
                    quantity, reward_id,
                ),
            )

    def take_stock(self, reward_id):
        """Entrega una unidad: baja la cantidad en 1. Sin límite (None) no
        cambia nada; si ya no quedan, avisa. Devuelve cuántas quedan (o None)."""
        current = self.reward(reward_id)
        if current.quantity is None:
            return None
        if current.quantity <= 0:
            raise TrackerError(f"«{current.name}» está agotado.")
        with self._db:
            self._db.execute(
                "UPDATE rewards SET quantity = quantity - 1 WHERE id = ?",
                (reward_id,),
            )
        return current.quantity - 1

    def delete_reward(self, reward_id):
        """Borra el premio (y lo quita de 'siguiente premio' si lo era)."""
        self.reward(reward_id)
        with self._db:
            self._db.execute("DELETE FROM rewards WHERE id = ?", (reward_id,))
            self._db.execute(
                "DELETE FROM meta WHERE key = 'next_reward' AND value = ?",
                (str(reward_id),),
            )

    def next_reward_id(self):
        """El premio elegido para el proximo Reward time, o None."""
        row = self._db.execute(
            "SELECT value FROM meta WHERE key = 'next_reward'"
        ).fetchone()
        if row is None:
            return None
        try:
            chosen = int(row["value"])
        except ValueError:
            return None
        exists = self._db.execute(
            "SELECT 1 FROM rewards WHERE id = ?", (chosen,)
        ).fetchone()
        return chosen if exists else None

    def set_next_reward(self, reward_id):
        """Elige el premio del proximo Reward time (None = ninguno)."""
        if reward_id is None:
            with self._db:
                self._db.execute("DELETE FROM meta WHERE key = 'next_reward'")
            return
        self.reward(reward_id)
        self._set_meta("next_reward", reward_id)

    def save_class_session(self, class_id, record, day=None):
        """Guarda el registro de una clase dada (ClassSession.record())."""
        self._class(class_id)
        text = json.dumps(record, ensure_ascii=False)
        with self._db:
            cursor = self._db.execute(
                "INSERT INTO class_sessions (class_id, day, saved_at, record) "
                "VALUES (?, ?, ?, ?)",
                (class_id, day or _today(), _now(), text),
            )
        return cursor.lastrowid

    def class_sessions(self, class_id, limit=20):
        """Las ultimas clases guardadas, de la mas reciente a la mas antigua.

        Cada una es un dict con id, day, saved_at y record.
        """
        self._class(class_id)
        rows = self._db.execute(
            "SELECT id, day, saved_at, record FROM class_sessions "
            "WHERE class_id = ? ORDER BY id DESC LIMIT ?",
            (class_id, limit),
        ).fetchall()
        sessions = []
        for row in rows:
            try:
                record = json.loads(row["record"])
            except ValueError:
                continue  # un registro danado no debe romper la lista
            sessions.append({
                "id": row["id"],
                "day": row["day"],
                "saved_at": row["saved_at"],
                "record": record,
            })
        return sessions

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