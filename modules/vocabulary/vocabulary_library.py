import re
import shutil
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from core.settings import default_settings_path
from core.word_categories import valid_category
from modules.vocabulary.vocabulary_manager import VocabEntry, normalize

SCHEMA_VERSION = 2
IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")

COLUMNS = (
    "id, word, meaning, definition, example, image_file, provider, "
    "image_ref, author, license_info, source_url, added_at, category"
)


class LibraryError(Exception):
    """Error de la biblioteca de vocabulario, con un mensaje legible."""


@dataclass(frozen=True)
class LibraryEntry:
    """Una palabra aprobada y guardada, con los datos de su imagen."""

    id: int
    word: str
    meaning: str
    definition: str
    example: str
    image_file: str    # nombre del archivo dentro de images/; vacío = sin imagen
    provider: str      # por ejemplo "pixabay" o "local"
    image_ref: str     # id de la imagen en el proveedor
    author: str
    license_info: str
    source_url: str
    added_at: str
    category: str = ""  # tipo de palabra (phrasal verb, noun...); vacío = ninguno


def default_library_folder():
    """Junto a settings.json, en la carpeta de datos del usuario."""
    return default_settings_path().parent / "vocabulary"


def _clean(text):
    return " ".join(str(text).split())


def _now():
    return datetime.now().isoformat(timespec="seconds")


def _slug(word):
    return re.sub(r"[^a-z0-9]+", "-", word.lower()).strip("-")[:30] or "word"


def _to_entry(row):
    return LibraryEntry(
        row["id"], row["word"], row["meaning"], row["definition"],
        row["example"], row["image_file"], row["provider"], row["image_ref"],
        row["author"], row["license_info"], row["source_url"], row["added_at"],
        row["category"],
    )


class VocabularyLibrary:
    """Las palabras de vocabulario aprobadas, guardadas en el computador del
    profesor. Es independiente de la sesión de la clase: lo que se guarda aquí
    se puede volver a usar en cualquier clase y sin internet.

    Debe usarse desde un solo hilo (el de la interfaz).
    """

    def __init__(self, folder=None):
        self.folder = Path(folder) if folder is not None else default_library_folder()
        self.images_folder = self.folder / "images"
        self._db = None
        try:
            self.images_folder.mkdir(parents=True, exist_ok=True)
            self._db = sqlite3.connect(str(self.folder / "vocabulary.db"))
            self._db.row_factory = sqlite3.Row
            self._create_schema()
        except (sqlite3.Error, OSError) as error:
            self.close()  # que no quede el archivo bloqueado
            raise LibraryError(
                f"No se pudo abrir la biblioteca de vocabulario: {error}"
            ) from error
        except LibraryError:
            self.close()
            raise

    def _create_schema(self):
        version = self._db.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            raise LibraryError(
                "Esta biblioteca la creó una versión más nueva de Hey Cam."
            )
        self._db.executescript(
            """
            CREATE TABLE IF NOT EXISTS entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                word TEXT NOT NULL,
                meaning TEXT NOT NULL DEFAULT '',
                word_key TEXT NOT NULL,
                meaning_key TEXT NOT NULL,
                definition TEXT NOT NULL DEFAULT '',
                example TEXT NOT NULL DEFAULT '',
                image_file TEXT NOT NULL DEFAULT '',
                provider TEXT NOT NULL DEFAULT '',
                image_ref TEXT NOT NULL DEFAULT '',
                author TEXT NOT NULL DEFAULT '',
                license_info TEXT NOT NULL DEFAULT '',
                source_url TEXT NOT NULL DEFAULT '',
                added_at TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT '',
                UNIQUE (word_key, meaning_key)
            );
            """
        )
        # Una biblioteca de la versión 1 todavía no tiene el tipo de palabra
        columns = {row[1] for row in self._db.execute("PRAGMA table_info(entries)")}
        if "category" not in columns:
            self._db.execute(
                "ALTER TABLE entries ADD COLUMN category TEXT NOT NULL DEFAULT ''"
            )
        self._db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    def close(self):
        if self._db is not None:
            try:
                self._db.close()
            except sqlite3.Error:
                pass
            self._db = None

    # ---------- consultas ----------

    def find(self, word):
        """Todas las entradas de una palabra (puede tener varios sentidos)."""
        rows = self._db.execute(
            f"SELECT {COLUMNS} FROM entries WHERE word_key = ? ORDER BY id",
            (normalize(word),),
        ).fetchall()
        return [_to_entry(row) for row in rows]

    def get(self, word, meaning=""):
        """La entrada exacta de una palabra con un sentido, o None."""
        row = self._db.execute(
            f"SELECT {COLUMNS} FROM entries WHERE word_key = ? AND meaning_key = ?",
            (normalize(word), normalize(meaning)),
        ).fetchone()
        return _to_entry(row) if row is not None else None

    def _get_by_id(self, entry_id):
        row = self._db.execute(
            f"SELECT {COLUMNS} FROM entries WHERE id = ?", (entry_id,)
        ).fetchone()
        return _to_entry(row)

    def all_entries(self):
        rows = self._db.execute(
            f"SELECT {COLUMNS} FROM entries ORDER BY id"
        ).fetchall()
        return [_to_entry(row) for row in rows]

    def count(self):
        return self._db.execute("SELECT COUNT(*) FROM entries").fetchone()[0]

    def words(self):
        """Las palabras guardadas, sin repetir y en orden alfabético."""
        rows = self._db.execute(
            "SELECT word, word_key FROM entries ORDER BY word_key, id"
        ).fetchall()
        seen, result = set(), []
        for row in rows:
            if row["word_key"] not in seen:
                seen.add(row["word_key"])
                result.append(row["word"])
        return result

    def categories(self):
        """El tipo de cada palabra que lo tiene: {palabra: tipo}."""
        rows = self._db.execute(
            "SELECT word, category FROM entries WHERE category != '' ORDER BY id"
        ).fetchall()
        result = {}
        for row in rows:
            result.setdefault(normalize(row["word"]), row["category"])
        return result

    # ---------- guardar y quitar ----------

    def save(
        self,
        word,
        meaning="",
        definition="",
        example="",
        image_file="",
        provider="",
        image_ref="",
        author="",
        license_info="",
        source_url="",
        category=None,
    ):
        """Guarda una palabra. Si ya existía (misma palabra y mismo sentido), la
        actualiza en lugar de duplicarla. Devuelve la entrada guardada."""
        word = _clean(word)
        meaning = _clean(meaning)
        if not word:
            raise LibraryError("La palabra no puede estar vacía.")

        existing = self.get(word, meaning)
        if category is None:  # sin tipo nuevo: se conserva el que ya tenía
            kind = existing.category if existing is not None else ""
        else:
            kind = valid_category(category)
        values = (
            _clean(definition), _clean(example), image_file, provider,
            str(image_ref), _clean(author), _clean(license_info), source_url,
        )
        with self._db:
            if existing is None:
                cursor = self._db.execute(
                    "INSERT INTO entries (word, meaning, word_key, meaning_key, "
                    "definition, example, image_file, provider, image_ref, "
                    "author, license_info, source_url, added_at, category) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (word, meaning, normalize(word), normalize(meaning),
                     *values, _now(), kind),
                )
                entry_id = cursor.lastrowid
            else:
                self._db.execute(
                    "UPDATE entries SET word = ?, meaning = ?, definition = ?, "
                    "example = ?, image_file = ?, provider = ?, image_ref = ?, "
                    "author = ?, license_info = ?, source_url = ?, category = ? "
                    "WHERE id = ?",
                    (word, meaning, *values, kind, existing.id),
                )
                entry_id = existing.id

        if (
            existing is not None
            and existing.image_file
            and existing.image_file != image_file
        ):
            self._remove_image_if_unused(existing.image_file)
        return self._get_by_id(entry_id)

    def delete(self, entry_id):
        """Quita una entrada y su imagen (si ninguna otra la usa)."""
        row = self._db.execute(
            "SELECT image_file FROM entries WHERE id = ?", (entry_id,)
        ).fetchone()
        if row is None:
            return False
        with self._db:
            self._db.execute("DELETE FROM entries WHERE id = ?", (entry_id,))
        if row["image_file"]:
            self._remove_image_if_unused(row["image_file"])
        return True

    def _remove_image_if_unused(self, name):
        used = self._db.execute(
            "SELECT COUNT(*) FROM entries WHERE image_file = ?", (name,)
        ).fetchone()[0]
        if used:
            return
        try:
            (self.images_folder / Path(name).name).unlink()
        except OSError:
            pass  # si no se pudo borrar, no pasa nada: solo queda un archivo suelto

    # ---------- imágenes ----------

    def import_image(self, source, word):
        """Copia una imagen del computador a la biblioteca. Devuelve el nombre
        con el que quedó guardada (sin carpeta)."""
        source = Path(source)
        extension = source.suffix.lower()
        if extension not in IMAGE_EXTENSIONS:
            raise LibraryError("La imagen debe ser PNG, JPG, WEBP, BMP o GIF.")
        if not source.is_file():
            raise LibraryError("No se encontró el archivo de la imagen.")
        name = f"{_slug(word)}-{uuid.uuid4().hex[:8]}{extension}"
        try:
            shutil.copy2(source, self.images_folder / name)
        except OSError as error:
            raise LibraryError(f"No se pudo copiar la imagen: {error}") from error
        return name

    def import_image_data(self, data, extension, word):
        """Guarda en la biblioteca una imagen que ya está en memoria (por
        ejemplo, una descargada). Devuelve el nombre con el que quedó guardada."""
        extension = str(extension).lower()
        if extension not in IMAGE_EXTENSIONS:
            raise LibraryError("La imagen debe ser PNG, JPG, WEBP, BMP o GIF.")
        if not data:
            raise LibraryError("La imagen está vacía.")
        name = f"{_slug(word)}-{uuid.uuid4().hex[:8]}{extension}"
        try:
            (self.images_folder / name).write_bytes(data)
        except OSError as error:
            raise LibraryError(f"No se pudo guardar la imagen: {error}") from error
        return name

    def image_path(self, entry):
        """Ruta completa de la imagen de una entrada, o '' si no tiene o ya no
        está en la carpeta."""
        if not entry.image_file:
            return ""
        path = self.images_folder / Path(entry.image_file).name
        return str(path) if path.is_file() else ""

    def to_session_entry(self, entry):
        """La entrada, lista para mostrarse en la clase."""
        return VocabEntry(
            word=entry.word,
            definition=entry.definition,
            example=entry.example,
            image_path=self.image_path(entry),
            meaning=entry.meaning,
            category=entry.category,
        )
