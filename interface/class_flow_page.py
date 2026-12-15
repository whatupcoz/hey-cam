"""Pagina de Class Flow del panel del profesor.

Solo presenta la clase en marcha y avisa que boton se pulso; no tiene
logica de la clase ni reinicia nada. Los datos llegan por `set_class`.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.class_plan import TARGET_MINUTES
from interface import icons, theme
from interface.objectives_card import ObjectivesCard

MARKERS = {"done": "\u2713", "current": "\u25b6", "pending": "\u25cb",
           "skipped": "\u2013"}
ROW_COLORS = {"done": theme.GREEN, "current": theme.CREAM,
              "pending": theme.MUTED, "skipped": theme.PENDING}
PROGRESS_STEPS = 1000


class ClassFlowPage(QWidget):
    def __init__(self):
        super().__init__()
        self.on_action = None   # funcion(nombre): pause, skip, end, setup
        self.on_show_toggle = None  # funcion(): cambiar "mostrar a estudiantes"
        self._last = None
        self._setup_open = False  # la preparacion de la clase esta a la vista
        self._objectives_open = False  # la tarjeta de objetivos esta abierta
        self.setup_view = None

        column = QVBoxLayout(self)
        self._column = column
        column.setContentsMargins(36, 32, 36, 32)
        column.setSpacing(14)
        column.addLayout(self._build_header())

        # Lo que ven los estudiantes (el mismo ajuste de Display Settings)
        self.show_button = QPushButton()
        self.show_button.setObjectName("toggle")
        self.show_button.setCheckable(True)
        self.show_button.setFixedWidth(260)
        self.show_button.setCursor(Qt.PointingHandCursor)
        self.show_button.clicked.connect(self._on_show_clicked)
        column.addWidget(self.show_button, 0, Qt.AlignLeft)
        self.set_shown(False)

        # Objetivos de clase: siempre a mano, con o sin clase en marcha. Abierta
        # toma toda la pagina (lo demas se esconde) para que nada se desborde.
        self.objectives_card = ObjectivesCard()
        self.objectives_card.expanded_changed.connect(self._on_objectives_toggled)
        column.addWidget(self.objectives_card)
        self.objectives_card.setVisible(False)   # solo con una clase en marcha

        # Sin clase en marcha
        self.idle_box = QWidget()
        idle = QVBoxLayout(self.idle_box)
        idle.setContentsMargins(0, 0, 0, 0)
        idle.setSpacing(14)
        text = QLabel("No class is running. Set up the plan and start whenever "
                      "you are ready; you can also say \u201cstart class\u201d.")
        text.setObjectName("pageText")
        text.setWordWrap(True)
        idle.addWidget(text)
        idle.addWidget(self._action("Set up class", "setup"), 0, Qt.AlignLeft)
        column.addWidget(self.idle_box)

        # Con la clase en marcha
        self.active_box = QWidget()
        active = QVBoxLayout(self.active_box)
        active.setContentsMargins(0, 0, 0, 0)
        active.setSpacing(10)
        self.stage_label = QLabel("")
        self.stage_label.setObjectName("cfStage")
        self.clock_label = QLabel("")
        self.clock_label.setObjectName("cfClock")
        self.note_label = QLabel("")
        self.note_label.setObjectName("pageText")
        self.progress = QProgressBar()
        self.progress.setObjectName("cfProgress")
        self.progress.setRange(0, PROGRESS_STEPS)
        self.progress.setTextVisible(False)
        active.addWidget(self.stage_label)
        active.addWidget(self.clock_label)
        active.addWidget(self.note_label)
        active.addWidget(self.progress)
        self.rows_box = QVBoxLayout()
        self.rows_box.setSpacing(4)
        active.addLayout(self.rows_box)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        self.pause_button = self._action("Pause", "pause")
        self.skip_button = self._action("Next stage", "skip")
        self.end_button = self._action("End class", "end")
        for button in (self.pause_button, self.skip_button, self.end_button):
            buttons.addWidget(button)
        buttons.addStretch(1)
        active.addLayout(buttons)
        column.addWidget(self.active_box)

        # Preparacion de la clase: la aloja el panel la primera vez que hace falta
        self.setup_host = QVBoxLayout()
        self.setup_host.setContentsMargins(0, 0, 0, 0)
        column.addLayout(self.setup_host)

        column.addStretch(1)
        self.set_class(None, (), 0.0)

    def _build_header(self):
        """Icono, titulo, una linea que explica y la duracion de la clase."""
        row = QHBoxLayout()
        row.setSpacing(14)
        icon = QLabel()
        icon.setPixmap(icons.icon("layers", theme.TEAL_BRIGHT, 40).pixmap(40, 40))
        icon.setFixedSize(40, 40)
        row.addWidget(icon, 0, Qt.AlignVCenter)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        title = QLabel("Class Flow")
        title.setObjectName("pageTitle")
        texts.addWidget(title)
        note = QLabel("Set the stages and time for your class.")
        note.setObjectName("pageSubtitle")
        texts.addWidget(note)
        row.addLayout(texts, 1)
        badge = QLabel(f"  Class duration:  {TARGET_MINUTES} min  ")
        badge.setStyleSheet(
            f"color: {theme.CREAM}; background-color: {theme.PANEL_CARD};"
            f"border: 2px solid {theme.PANEL_LINE}; border-radius: 16px;"
            "padding: 7px 12px; font-size: 14px; font-weight: bold;"
        )
        badge.setTextFormat(Qt.PlainText)
        row.addWidget(badge, 0, Qt.AlignVCenter)
        return row

    def _action(self, text, name):
        button = QPushButton(text)
        button.setObjectName("action")
        button.setCursor(Qt.PointingHandCursor)
        button.clicked.connect(lambda checked=False, n=name: self._emit(n))
        return button

    def _emit(self, name):
        if self.on_action is not None:
            self.on_action(name)

    def _on_show_clicked(self):
        if self.on_show_toggle is not None:
            self.on_show_toggle()

    # ---------- uso desde afuera ----------

    def set_shown(self, shown):
        self.show_button.blockSignals(True)
        self.show_button.setChecked(bool(shown))
        self.show_button.blockSignals(False)
        self.show_button.setText(
            "Students see the stage bar" if shown else "Students do not see it"
        )

    def host_setup(self, view):
        """Aloja la preparacion de la clase en la pagina (una sola vez)."""
        if self.setup_view is not None:
            return
        self.setup_view = view
        view.on_cancel = lambda: self.show_setup(False)
        self.setup_host.addWidget(view)
        self._update_boxes()

    def show_setup(self, show):
        """Muestra u oculta la preparacion de la clase en lugar del estado
        'sin clase'. Con una clase en marcha no se muestra."""
        self._setup_open = bool(show)
        self._update_boxes()

    def showEvent(self, event):
        super().showEvent(event)
        self._open_setup_if_idle()

    def _open_setup_if_idle(self):
        """Sin clase en marcha, la pagina abre directo la preparacion (grupos,
        objetivos y etapas): no hace falta pulsar nada primero."""
        running = self._last is not None and self._last[0] is not None
        if not running and not self._setup_open:
            self._emit("setup")

    def _on_objectives_toggled(self, expanded):
        self._objectives_open = bool(expanded)
        self._update_boxes()

    def _update_boxes(self):
        running = self._last is not None and self._last[0] is not None
        free = not self._objectives_open   # con los objetivos abiertos, solo ellos
        # La tarjeta plegable es para la clase en marcha; antes de empezar, los
        # objetivos son un paso de la preparacion
        self.objectives_card.setVisible(running)
        setup_visible = (
            self._setup_open and not running and self.setup_view is not None
            and free
        )
        self.idle_box.setVisible(
            not running and not setup_visible and free
        )
        self.active_box.setVisible(running and free)
        if self.setup_view is not None:
            self.setup_view.setVisible(setup_visible)
        # La preparacion ocupa todo el alto que sobra, con sus botones abajo
        self._column.setStretchFactor(self.setup_host, 100 if setup_visible else 0)

    def set_class(self, view, rows, fraction):
        """Muestra la clase en marcha; view None = no hay clase."""
        state = (view, rows, fraction)
        if state == self._last:
            return
        self._last = state
        running = view is not None
        if running:
            self._setup_open = False  # la clase empezo: la preparacion ya cumplio
        self._update_boxes()
        if not running:
            if self.isVisible():   # la clase termino: otra vez a la preparacion
                self._open_setup_if_idle()
            return

        self.stage_label.setText(view.title)
        self.clock_label.setText(view.clock)
        color = theme.GOLD if view.over else theme.TEAL_BRIGHT
        self.clock_label.setStyleSheet(f"color: {color};")
        notes = []
        if view.paused:
            notes.append("Paused")
        if view.status_text:
            notes.append(view.status_text)
        if view.skipped_essential:
            notes.append("Skipped: " + ", ".join(view.skipped_essential))
        self.note_label.setText(" \u00b7 ".join(notes))
        self.progress.setValue(int(fraction * PROGRESS_STEPS))
        self._set_rows(rows)

        live = not view.finished
        self.pause_button.setText("Resume" if view.paused else "Pause")
        for button in (self.pause_button, self.skip_button, self.end_button):
            button.setEnabled(live)

    def _set_rows(self, rows):
        while self.rows_box.count():
            widget = self.rows_box.takeAt(0).widget()
            if widget is not None:
                widget.deleteLater()
        for row in rows:
            line = QWidget()
            layout = QHBoxLayout(line)
            layout.setContentsMargins(0, 0, 0, 0)
            color = ROW_COLORS.get(row.status, theme.MUTED)
            name = QLabel(f"{MARKERS.get(row.status, '')}  {row.name}")
            clock = QLabel(row.time)
            weight = "bold" if row.status == "current" else "normal"
            for label in (name, clock):
                label.setStyleSheet(
                    f"color: {color}; font-size: 15px; font-weight: {weight};"
                )
            clock.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            layout.addWidget(name, 1)
            layout.addWidget(clock)
            self.rows_box.addWidget(line)
