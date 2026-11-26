import sys

from PySide6.QtWidgets import QApplication

from core.settings import Settings
from interface.dashboard import Dashboard


def main():
    app = QApplication(sys.argv)

    settings = Settings()
    settings.load()
    if settings.problem:
        print(settings.problem)

    dashboard = Dashboard(settings)
    dashboard.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()