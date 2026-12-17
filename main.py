import sys

from core import crash_diagnostics
from core.logging_setup import setup_logging, show_fatal_error


def main():
    log = setup_logging()
    # Si el motor de voz se cae sin avisar, deja pistas en crash.log
    crash_diagnostics.enable()

    # Las importaciones pesadas van dentro del try: si una librería falta o
    # está dañada en otro computador, se registra y se avisa en lugar de
    # cerrarse en silencio.
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox

        from core import single_instance

        from core.settings import Settings
        from core.sounds import start_keepalive, stop_keepalive
        from interface.app_controller import AppController
        from interface.fonts import install_fonts
    except Exception:
        log.exception("No se pudieron cargar los módulos de la aplicación")
        show_fatal_error()
        return 1

    try:
        app = QApplication(sys.argv)

        # Una sola copia a la vez: dos usarían el micrófono y las bases de datos
        if not single_instance.acquire():
            log.info("Hey Cam ya estaba abierta; se cierra esta segunda copia")
            QMessageBox.information(
                None, "Hey Cam", "Hey Cam is already open.\nCheck the taskbar."
            )
            return 0
        install_fonts(app)  # antes de crear ninguna ventana

        settings = Settings()
        settings.load()
        if settings.problem:
            log.warning(settings.problem)

        # Mantiene despierta la salida de audio para que no se pierda el
        # primer bip tras unos segundos de silencio
        start_keepalive()
        app.aboutToQuit.connect(stop_keepalive)

        controller = AppController(settings)  # no soltar: mantiene viva la app
        return app.exec()
    except Exception:
        log.exception("Error al iniciar Hey Cam")
        show_fatal_error()
        return 1


if __name__ == "__main__":
    sys.exit(main())