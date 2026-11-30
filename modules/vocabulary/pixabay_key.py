import os
import re
from pathlib import Path

from core.settings import default_settings_path

ENV_NAME = "PIXABAY_API_KEY"
KEY_PATTERN = re.compile(r"[A-Za-z0-9_-]{8,100}")


class KeyStoreError(Exception):
    """No se pudo guardar o borrar la clave; el mensaje es para el profesor
    y nunca contiene la clave."""


def default_key_path():
    """Junto a settings.json, fuera de la carpeta del proyecto y de la del
    vocabulario."""
    return default_settings_path().parent / "pixabay_key.txt"


def clean_key(text):
    """La clave sin espacios en los extremos, o '' si no tiene la forma de una
    clave de API."""
    key = str(text).strip()
    return key if KEY_PATTERN.fullmatch(key) else ""


def mask(key):
    """La clave para mostrar en pantalla: solo se ven sus últimos 4 caracteres."""
    if not key:
        return ""
    return "\u2022" * 8 + key[-4:] if len(key) >= 8 else "\u2022" * len(key)


class KeyStore:
    """Guarda y lee la clave de un servicio (Pixabay, Gemini...). Si existe la
    variable de entorno indicada, esa tiene prioridad sobre el archivo.

    environ y env_name se pueden pasar de fuera: así se prueba sin tocar el
    entorno real y se puede usar con otro servicio.
    """

    def __init__(self, path=None, environ=None, env_name=ENV_NAME):
        self.path = Path(path) if path is not None else default_key_path()
        self._environ = environ if environ is not None else os.environ
        self._env_name = env_name

    def _from_environment(self):
        return clean_key(self._environ.get(self._env_name, ""))

    def _from_file(self):
        try:
            return clean_key(self.path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            return ""

    def get(self):
        """La clave que se debe usar, o '' si no hay ninguna."""
        return self._from_environment() or self._from_file()

    def source(self):
        """De dónde sale la clave: 'environment', 'file' o '' si no hay."""
        if self._from_environment():
            return "environment"
        if self._from_file():
            return "file"
        return ""

    def save(self, text):
        """Guarda la clave en el archivo. Lanza KeyStoreError si no parece una
        clave o si no se pudo escribir."""
        key = clean_key(text)
        if not key:
            raise KeyStoreError(
                "Eso no parece una clave de API. Cópiala completa desde "
                "tu cuenta del servicio."
            )
        temporary = self.path.with_name(self.path.name + ".tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary.write_text(key, encoding="utf-8")
            temporary.replace(self.path)  # reemplazo de una sola vez
        except OSError as error:
            try:
                temporary.unlink()
            except OSError:
                pass
            raise KeyStoreError(f"No se pudo guardar la clave: {error}") from None

    def clear(self):
        """Borra la clave guardada en el archivo (no toca la variable de
        entorno)."""
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass
        except OSError as error:
            raise KeyStoreError(f"No se pudo borrar la clave: {error}") from None