import ctypes
import logging
import sys
from logging.handlers import RotatingFileHandler

from core.settings import default_settings_path

LOG_NAME = "heycam.log"
_qt_handler = None  # se guarda para que Python no lo descarte


def log_path():
    """Junto a settings.json, en la carpeta de datos del usuario."""
    return default_settings_path().parent / LOG_NAME


def setup_logging():
    """Configura el registro de eventos y errores. Devuelve el logger."""
    logger = logging.getLogger("heycam")
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")

    try:
        path = log_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            path, maxBytes=200_000, backupCount=1, encoding="utf-8"
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except OSError:
        pass  # sin permisos de escritura: la app sigue sin archivo de registro

    # Sin consola (versión empaquetada sin ventana negra) stderr no existe
    if sys.stderr is not None:
        console = logging.StreamHandler(sys.stderr)
        console.setFormatter(formatter)
        logger.addHandler(console)

    sys.excepthook = _log_uncaught
    _install_qt_handler(logger)
    logger.info("Hey Cam iniciado")
    return logger


def _log_uncaught(exc_type, exc_value, exc_traceback):
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return
    logging.getLogger("heycam").error(
        "Error no controlado", exc_info=(exc_type, exc_value, exc_traceback)
    )


def _install_qt_handler(logger):
    """Envía al registro los avisos y errores internos de Qt."""
    global _qt_handler
    try:
        from PySide6.QtCore import QtMsgType, qInstallMessageHandler
    except ImportError:
        return

    levels = {
        QtMsgType.QtDebugMsg: logging.DEBUG,
        QtMsgType.QtInfoMsg: logging.INFO,
        QtMsgType.QtWarningMsg: logging.WARNING,
        QtMsgType.QtCriticalMsg: logging.ERROR,
        QtMsgType.QtFatalMsg: logging.CRITICAL,
    }

    def handler(message_type, context, message):
        logger.log(levels.get(message_type, logging.WARNING), "Qt: %s", message)

    _qt_handler = handler
    qInstallMessageHandler(handler)


def show_fatal_error():
    """Cuadro de Windows que avisa que Hey Cam no pudo iniciar.

    No depende de Qt, así que funciona aunque Qt sea justo lo que falló.
    """
    message = (
        "Hey Cam no pudo iniciar.\n\n"
        "Los detalles están en este archivo:\n"
        f"{log_path()}"
    )
    try:
        ctypes.windll.user32.MessageBoxW(None, message, "Hey Cam", 0x10)
    except Exception:
        print(message)