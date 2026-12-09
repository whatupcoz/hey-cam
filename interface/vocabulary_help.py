"""De qué widget cuelga la ayuda rápida de vocabulario.

Si el widget pequeño de la palabra está a la vista, la ayuda cuelga de él. Si
no (todavía no hay clase, no se ha dicho ninguna palabra, o está oculto para los
estudiantes), se muestra uno de muestra con una palabra de ejemplo, para que la
ayuda pueda pedirse en cualquier momento. La muestra se va al cerrarse la ayuda.
"""

from types import SimpleNamespace

from PySide6.QtCore import Qt

from core.placement import inside
from interface.screens import classroom_area
from interface.vocabulary_display import (
    AmbientWidget,
    ImageCache,
    default_ambient_position,
)

SAMPLE_ENTRY = SimpleNamespace(
    word="work",
    definition="To do a job or task for money or a purpose.",
    example="She goes to work every morning.",
    image_path=None,
)


class VocabularySample(AmbientWidget):
    """El widget pequeño con una palabra de ejemplo. No se puede arrastrar ni
    recibe clics: solo está ahí mientras dura la ayuda."""

    def __init__(self):
        super().__init__(ImageCache())
        self.setWindowFlag(Qt.WindowTransparentForInput, True)
        self.set_state(SAMPLE_ENTRY, None, None, (1, 1), 1.0)

    def mousePressEvent(self, event):
        pass

    def show_at(self, cx, top):
        self.place(cx, top)
        self.show()
        self.raise_()


class VocabularyHelpAnchor:
    def __init__(self, controller):
        self._controller = controller  # VocabularyController
        self._sample = None

    def _saved_position(self):
        """(centro, arriba) donde está (o estaría) el widget pequeño."""
        saved = self._controller._settings.get("vocabulary_widget")
        if saved:
            cx, top = saved["cx"], saved["top"]
            if inside(classroom_area(), int(cx), int(top) + 20):
                return cx, top
        return default_ambient_position()

    def widget(self):
        """La ventana de la que cuelga la ayuda (la real, o la de muestra)."""
        controller = self._controller
        display = controller.display
        if (
            display is not None
            and controller._presenting
            and display.ambient.isVisible()
        ):
            return display.ambient
        if self._sample is None:
            self._sample = VocabularySample()
        self._sample.show_at(*self._saved_position())
        return self._sample

    def release(self):
        """Se cerró la ayuda: la muestra, si había, se va."""
        if self._sample is not None:
            self._sample.hide()

    def close(self):
        if self._sample is not None:
            self._sample.close()
            self._sample = None
