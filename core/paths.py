import sys
from pathlib import Path


def app_dir():
    """Carpeta donde viven los archivos de la aplicación.

    - Con Python normal: la raíz del proyecto.
    - Empaquetada con PyInstaller: la carpeta donde quedan los archivos incluidos.
    """
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent