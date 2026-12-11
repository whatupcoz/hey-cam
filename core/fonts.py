"""La tipografia de Hey Cam: que archivos de letra trae y como se llama.

Qt-free: solo dice donde estan los archivos. Cargarlos lo hace interface/fonts.py.
"""

from core.paths import app_dir

FAMILY = "Nunito"          # la letra de Hey Cam (SIL Open Font License)
FALLBACK_FAMILY = "Segoe UI"   # si los archivos faltan, se usa la de Windows
FILES = ("Nunito-Regular.ttf", "Nunito-Bold.ttf")


def fonts_folder():
    """Carpeta de las letras (funciona tambien empaquetada)."""
    return app_dir() / "assets" / "fonts"


def font_files(folder=None):
    """Los archivos de letra que existen, en orden. Los que falten se saltan."""
    base = folder if folder is not None else fonts_folder()
    return [base / name for name in FILES if (base / name).is_file()]
