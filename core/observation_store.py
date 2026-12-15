"""Guarda las observaciones del docente y los objetivos de cada clase.

Archivo SQLite APARTE (observations.db), en la misma carpeta de datos que
tracker.db. Mientras esto se explora no se toca tracker.db: si la idea no
sigue, basta con borrar observations.db.

- Los estudiantes se identifican por grupo (class_id de TrackerStore) y
  numero; los numeros nunca se reutilizan, asi que la pareja es estable.
- Los objetivos son de cada grupo y de cada clase del curso (1 a 18).
- Las notas no se borran: deshacer las marca como 'undone', igual que los
  tickets.
- Son datos privados del docente: nada de aqui se muestra a estudiantes.
- Debe usarse desde un solo hilo (el de la interfaz).
"""

import sqlite3
from datetime import datetime
from pathlib import Path

from core.course import clamp_lesson
from core.observations import Objective, Observation, clean_objectives
from core.settings import default_settings_path

SCHEMA_VERSION = 1

_COLUMNS = "id, number, code, aspect, modifier, lesson, stage, detail, created_at"


class ObservationStoreError(Exception):
    """Error al abrir o usar el archivo de observaciones, con un mensaje legible."""


def default_observations_path():
    """Junto a settings.json y tracker.db, en la carpeta de datos del usuario."""
    return default_settings_path().parent / "observations.db"


def _now():
    return datetime.now().isoformat(timespec="seconds")


class ObservationStore:
    def __init__(self, path=None):
        if path == ":memory:":
            target = ":memory:"
        else:
            target = Path(path) if path is not None else default_observations_path()
        self._db = None
        try:
            if isinstance(target, Path):
                target.parent.mkdir(parents=True, exist_ok=True)
            self._db = sqlite3.connect(str(target))
            self._db.row_factory = sqlite3.Row
            self._create_schema()
        except (sqlite3.Error, OSError) as error:
            self._close_quietly()  # que no quede el archivo bloqueado
            raise ObservationStoreError(
                f"No se pudo abrir el archivo de observaciones: {error}"
            ) from error
        except ObservationStoreError:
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
            raise ObservationStoreError(
                "Este archivo lo creo una version mas nueva de Hey Cam."
            )
        self._db.executescript(
            """
            CREATE TABLE IF NOT EXISTS objectives (
                class_id INTEGER NOT NULL,
                lesson INTEGER NOT NULL,
                position INTEGER NOT NULL,
                code TEXT NOT NULL,
                label TEXT NOT NULL,
                PRIMARY KEY (class_id, lesson, position)
            );
            CREATE TABLE IF NOT EXISTS observations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                class_id INTEGER NOT NULL,
                period INTEGER NOT NULL,
                lesson INTEGER NOT NULL,
                number INTEGER NOT NULL,
                code TEXT NOT NULL,
                aspect TEXT NOT NULL DEFAULT '',
                modifier TEXT NOT NULL,
                stage TEXT,
                detail TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                undone INTEGER NOT NULL DEFAULT 0
            );
            CREATE INDEX IF NOT EXISTS observations_by_class
                ON observations (class_id, period, lesson);
            """
        )
        self._db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    def close(self):
        self._close_quietly()

    # ---------- objetivos por clase ----------

    def set_objectives(self, class_id, lesson, items):
        """Reemplaza los objetivos de esa clase del grupo.

        `items` son pares (codigo, descripcion); se limpian con
        clean_objectives (puede lanzar ObservationError). Una lista vacia
        deja la clase sin objetivos. Devuelve los objetivos guardados.
        """
        objectives = clean_objectives(items)
        lesson = clamp_lesson(lesson)
        with self._db:
            self._db.execute(
                "DELETE FROM objectives WHERE class_id = ? AND lesson = ?",
                (class_id, lesson),
            )
            for position, objective in enumerate(objectives):
                self._db.execute(
                    "INSERT INTO objectives (class_id, lesson, position, code, label) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (class_id, lesson, position, objective.code, objective.label),
                )
        return objectives

    def objectives(self, class_id, lesson):
        """Los objetivos de esa clase del grupo, en orden (puede ser [])."""
        rows = self._db.execute(
            "SELECT code, label FROM objectives "
            "WHERE class_id = ? AND lesson = ? ORDER BY position",
            (class_id, clamp_lesson(lesson)),
        ).fetchall()
        return [Objective(r["code"], r["label"]) for r in rows]

    def planned_lessons(self, class_id):
        """{clase: [Objective]} de las clases del grupo que tienen objetivos."""
        rows = self._db.execute(
            "SELECT lesson, code, label FROM objectives "
            "WHERE class_id = ? ORDER BY lesson, position",
            (class_id,),
        ).fetchall()
        plan = {}
        for row in rows:
            plan.setdefault(row["lesson"], []).append(
                Objective(row["code"], row["label"])
            )
        return plan

    # ---------- notas ----------

    def add(self, class_id, period, observation):
        """Guarda una Observation ya validada (new_observation). Devuelve su id."""
        with self._db:
            cursor = self._db.execute(
                "INSERT INTO observations "
                "(class_id, period, lesson, number, code, aspect, modifier, "
                "stage, detail, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    class_id, period, observation.lesson, observation.number,
                    observation.code, observation.aspect, observation.modifier,
                    observation.stage, observation.detail,
                    observation.created_at or _now(),
                ),
            )
        return cursor.lastrowid

    def observations(self, class_id, period=None, lesson=None, since=None):
        """Notas vigentes del grupo, en el orden en que se tomaron.

        Con `period` y/o `lesson` se filtran por periodo y por clase; con
        `since` (fecha-hora) solo las tomadas desde ese momento.
        """
        sql = f"SELECT {_COLUMNS} FROM observations WHERE class_id = ? AND undone = 0"
        params = [class_id]
        if period is not None:
            sql += " AND period = ?"
            params.append(period)
        if lesson is not None:
            sql += " AND lesson = ?"
            params.append(clamp_lesson(lesson))
        if since is not None:
            sql += " AND created_at >= ?"
            params.append(since)
        sql += " ORDER BY id"
        rows = self._db.execute(sql, params).fetchall()
        return [self._observation(r) for r in rows]

    def undo_last(self, class_id):
        """Anula la ultima nota vigente del grupo. Devuelve cual fue, o None."""
        row = self._db.execute(
            f"SELECT {_COLUMNS} FROM observations "
            "WHERE class_id = ? AND undone = 0 ORDER BY id DESC LIMIT 1",
            (class_id,),
        ).fetchone()
        if row is None:
            return None
        with self._db:
            self._db.execute(
                "UPDATE observations SET undone = 1 WHERE id = ?", (row["id"],)
            )
        return self._observation(row)

    @staticmethod
    def _observation(row):
        return Observation(
            number=row["number"],
            code=row["code"],
            modifier=row["modifier"],
            lesson=row["lesson"],
            stage=row["stage"],
            aspect=row["aspect"],
            detail=row["detail"],
            created_at=row["created_at"],
        )