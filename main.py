import sys

from core.logging_setup import setup_logging, show_fatal_error


def main():
    log = setup_logging()

    # Las importaciones pesadas van dentro del try: si una librería falta o
    # está dañada en otro computador, se registra y se avisa en lugar de
    # cerrarse en silencio.
    try:
        from PySide6.QtWidgets import QApplication

        from core.settings import Settings
        from interface.dashboard import Dashboard
    except Exception:
        log.exception("No se pudieron cargar los módulos de la aplicación")
        show_fatal_error()
        return 1

    try:
        app = QApplication(sys.argv)

        settings = Settings()
        settings.load()
        if settings.problem:
            log.warning(settings.problem)

        dashboard = Dashboard(settings)
        dashboard.show()
        return app.exec()
    except Exception:
        log.exception("Error al iniciar Hey Cam")
        show_fatal_error()
        return 1


if __name__ == "__main__":
    sys.exit(main())