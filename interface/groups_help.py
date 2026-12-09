"""El panel de grupos que ve la ayuda rápida de grupos.

Si ya hay grupos en pantalla, la ayuda flota sobre ellos. Si no, se muestra un
panel de muestra con equipos inventados (sin tocar los grupos reales), para que
la ayuda se pueda pedir en cualquier momento y tenga algo de fondo. El panel de
muestra se va al cerrarse la ayuda.
"""

from PySide6.QtCore import Qt

from interface.groups_display import GroupsDisplay

SAMPLE_GROUPS = (
    ("Isabella", "Lucia"),
    ("Petunia", "Felipe"),
    ("Martina", "Marco"),
    ("Pepe", "Susana"),
)


class _NoBackdrop:
    """La ayuda ya pone su propio fondo difuminado: el panel de muestra no
    necesita el suyo."""

    on_clicked = None

    def show_over(self, exclude=()):
        return True

    def _raise_overlays(self, exclude=()):
        pass

    def hide(self):
        pass

    def isVisible(self):
        return False


class GroupsHelpAnchor:
    def __init__(self, tracker_controller):
        self._tracker = tracker_controller  # TrackerController
        self._sample = None

    def _real_display(self):
        panel = self._tracker.groups_panel
        display = panel.display if panel is not None else None
        if display is not None and display.isVisible():
            return display
        return None

    def widget(self):
        """El panel de grupos de donde cuelga la ayuda (el real, o el de muestra)."""
        real = self._real_display()
        if real is not None:
            return real
        if self._sample is None:
            self._sample = GroupsDisplay()
            self._sample._backdrop = _NoBackdrop()
            self._sample.setWindowFlag(Qt.WindowTransparentForInput, True)
        self._sample.show_groups([list(g) for g in SAMPLE_GROUPS], animate=False)
        return self._sample

    def rect(self):
        geo = self.widget().geometry()
        return (geo.x(), geo.y(), geo.width(), geo.height())

    def release(self):
        """Se cerró la ayuda: el panel de muestra, si había, se va."""
        if self._sample is not None:
            self._sample.hide()

    def close(self):
        if self._sample is not None:
            self._sample.close()
            self._sample = None
