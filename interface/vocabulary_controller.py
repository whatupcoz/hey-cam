from PySide6.QtWidgets import QMessageBox

from interface.vocabulary_display import VocabularyDisplay
from interface.vocabulary_panel import VocabularyPanel
from modules.vocabulary.vocabulary_library import LibraryError, VocabularyLibrary


class VocabularyController:
    """Abre y cierra el vocabulario: la biblioteca, las ventanas para la clase y
    el panel privado del profesor.

    Todo se crea la primera vez que se necesita, así que no suma nada al
    arranque de Hey Cam si no se usa, y un problema con la biblioteca no afecta
    al timer.
    """

    def __init__(self, parent, settings):
        self._parent = parent
        self._settings = settings
        self.library = None
        self.display = None
        self.panel = None

    def _ensure(self):
        """Crea todo la primera vez. Devuelve False si no se pudo."""
        if self.panel is not None:
            return True
        try:
            self.library = VocabularyLibrary()
        except LibraryError as error:
            QMessageBox.warning(self._parent, "Hey Cam", str(error))
            return False

        self.display = VocabularyDisplay()
        saved = self._settings.get("vocabulary_widget")
        if saved:
            self.display.set_ambient_position(saved["cx"], saved["top"])
        self.display.on_ambient_moved = self._remember_position
        self.panel = VocabularyPanel(self.library, self.display)
        return True

    def _remember_position(self, cx, top):
        self._settings.set("vocabulary_widget", {"cx": cx, "top": top})
        self._settings.save()

    def open_panel(self):
        """Abre el panel privado del vocabulario."""
        if self._ensure():
            self.panel.show_panel()

    def close(self):
        if self.panel is not None:
            self.panel.close()
        if self.display is not None:
            self.display.shutdown()
        if self.library is not None:
            self.library.close()
        self.panel = None
        self.display = None
        self.library = None