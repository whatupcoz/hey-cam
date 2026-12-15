"""Tarjetas "Your groups" de la preparacion de clase.

Una tarjeta por grupo (nombre, estudiantes, clase del curso y objetivos de esa
clase) y un boton para crear otro. Al pulsar una tarjeta se avisa con
`chosen(id)`; quien la usa decide que hacer. Solo presenta: los datos llegan
ya listos en GroupCard (core/group_cards.py).
"""

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.group_cards import detail_text, objectives_line
from interface import icons, theme
from interface.fit_label import FitLabel

TILE_W = 220
TILE_H = 92
STRIP_H = TILE_H + 22   # con lugar para la barra de desplazamiento

STYLE = f"""
QFrame#groupTile {{
    background-color: {theme.PANEL_FIELD}; border: 2px solid {theme.PANEL_LINE};
    border-radius: 16px;
}}
QFrame#groupTile:hover {{ border-color: {theme.TEAL_BRIGHT}; }}
QFrame#groupTile[active="true"] {{
    border-color: {theme.TEAL_BRIGHT}; background-color: rgba(31, 138, 138, 60);
}}
QFrame#groupTile QLabel {{ background: transparent; }}
QLabel#tileName {{ color: {theme.CREAM}; font-size: 16px; font-weight: bold; }}
QLabel#tileText {{ color: {theme.MUTED}; font-size: 13px; }}
QLabel#tileCodes {{ color: {theme.TEAL_BRIGHT}; font-size: 13px; font-weight: bold; }}
QLabel#tileCodes[empty="true"] {{ color: {theme.PANEL_OFF}; font-weight: normal; }}
QPushButton#tilePencil {{
    background-color: transparent; border: 2px solid {theme.PANEL_LINE};
    border-radius: 13px;
}}
QPushButton#tilePencil:hover {{ border-color: {theme.TEAL_BRIGHT}; }}
QLabel#tileActive {{
    color: {theme.NAVY}; background-color: {theme.TEAL_BRIGHT};
    border-radius: 9px; padding: 1px 8px; font-size: 11px; font-weight: bold;
}}
QPushButton#tileNew {{
    background-color: transparent; color: {theme.CREAM};
    border: 2px dashed {theme.PANEL_LINE}; border-radius: 16px;
    font-size: 14px; padding: 8px 14px;
}}
QPushButton#tileNew:hover {{ border-color: {theme.TEAL_BRIGHT}; }}
QScrollArea {{ border: none; background: transparent; }}
QLabel#moreHint {{ color: {theme.MUTED}; font-size: 12px; }}
QPushButton#moreArrow {{
    background-color: {theme.PANEL_FIELD}; border: 2px solid {theme.PANEL_LINE};
    border-radius: 13px;
}}
QPushButton#moreArrow:hover {{ border-color: {theme.TEAL_BRIGHT}; }}
QPushButton#moreArrow:disabled {{ background-color: transparent; }}
"""


def _repolish(widget):
    widget.style().unpolish(widget)
    widget.style().polish(widget)


class _HScroll(QScrollArea):
    """Area con desplazamiento horizontal: la rueda del raton tambien mueve
    hacia los lados."""

    def wheelEvent(self, event):
        bar = self.horizontalScrollBar()
        if bar.maximum() > 0:
            delta = event.angleDelta().y() or event.angleDelta().x()
            bar.setValue(bar.value() - delta)
            event.accept()
        else:
            super().wheelEvent(event)


class _Tile(QFrame):
    clicked = Signal(int)
    edit_clicked = Signal(int)

    def __init__(self, card, active):
        super().__init__()
        self._id = card.id
        self.card_id = card.id
        self.setObjectName("groupTile")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedSize(TILE_W, TILE_H)
        self.setCursor(Qt.PointingHandCursor)
        self.setProperty("active", bool(active))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(2)
        top = QHBoxLayout()
        top.setSpacing(6)
        name = FitLabel(card.name, 16, 11)
        name.setObjectName("tileName")
        name.setTextFormat(Qt.PlainText)
        top.addWidget(name, 1)
        pencil = QPushButton()
        pencil.setObjectName("tilePencil")
        pencil.setFixedSize(26, 26)
        pencil.setCursor(Qt.PointingHandCursor)
        pencil.setFocusPolicy(Qt.NoFocus)
        pencil.setIcon(icons.icon("pencil", theme.CREAM, 14))
        pencil.setToolTip("Edit group and students")
        pencil.clicked.connect(lambda checked=False: self.edit_clicked.emit(self._id))
        top.addWidget(pencil, 0, Qt.AlignVCenter)
        layout.addLayout(top)
        detail = QLabel(detail_text(card))
        detail.setObjectName("tileText")
        layout.addWidget(detail)
        codes = FitLabel(objectives_line(card), 13, 10, bold=True)
        codes.setObjectName("tileCodes")
        codes.setProperty("empty", not card.objectives)
        codes.setTextFormat(Qt.PlainText)
        layout.addWidget(codes)
        layout.addStretch(1)
        for label in self.findChildren(QLabel):
            label.setAttribute(Qt.WA_TransparentForMouseEvents, True)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self._id)
        super().mousePressEvent(event)


class GroupTiles(QWidget):
    chosen = Signal(int)
    edit_requested = Signal(int)
    new_requested = Signal()

    def __init__(self):
        super().__init__()
        self.setStyleSheet(STYLE)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.scroll = _HScroll()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFixedHeight(STRIP_H)
        self.strip = QWidget()
        self.strip.setStyleSheet("background: transparent;")
        self.row = QHBoxLayout(self.strip)
        self.row.setContentsMargins(0, 0, 0, 0)
        self.row.setSpacing(10)
        self.scroll.setWidget(self.strip)
        outer.addWidget(self.scroll)

        # Ayuda discreta: solo aparece si hay mas grupos de los que caben
        self.more = QWidget()
        more = QHBoxLayout(self.more)
        more.setContentsMargins(0, 0, 0, 0)
        more.setSpacing(6)
        more.addStretch(1)
        self.left_arrow = self._arrow("arrow-left", -1)
        self.right_arrow = self._arrow("arrow-right", 1)
        more.addWidget(self.left_arrow)
        more.addWidget(self.right_arrow)
        more.addStretch(1)
        outer.addWidget(self.more)
        self.more.setVisible(False)
        bar = self.scroll.horizontalScrollBar()
        bar.rangeChanged.connect(lambda *_: self._update_more())
        bar.valueChanged.connect(lambda *_: self._update_more())

    def _arrow(self, icon_name, direction):
        button = QPushButton()
        button.setObjectName("moreArrow")
        button.setFixedSize(26, 26)
        button.setCursor(Qt.PointingHandCursor)
        button.setFocusPolicy(Qt.NoFocus)
        button.setIcon(icons.icon(icon_name, theme.CREAM, 14))
        button.clicked.connect(
            lambda checked=False, d=direction: self._scroll_by(d)
        )
        return button

    def _scroll_by(self, direction):
        bar = self.scroll.horizontalScrollBar()
        bar.setValue(bar.value() + direction * (TILE_W + 10))

    def _update_more(self):
        bar = self.scroll.horizontalScrollBar()
        self.more.setVisible(bar.maximum() > 0)
        self.left_arrow.setEnabled(bar.value() > bar.minimum())
        self.right_arrow.setEnabled(bar.value() < bar.maximum())

    def mark_active(self, class_id):
        """Marca una tarjeta como activa al instante (antes de que el resto de
        la app termine de ponerse al dia)."""
        for index in range(self.row.count()):
            tile = self.row.itemAt(index).widget()
            if isinstance(tile, _Tile):
                tile.setProperty("active", tile.card_id == class_id)
                _repolish(tile)

    def set_groups(self, cards, active_id):
        """Pone las tarjetas (GroupCard) y marca la del grupo activo. La fila
        se queda donde estaba y solo se mueve si la tarjeta activa no se ve
        completa."""
        kept = self.scroll.horizontalScrollBar().value()
        self._active_tile = None
        while self.row.count():
            item = self.row.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        for card in cards:
            tile = _Tile(card, card.id == active_id)
            if card.id == active_id:
                self._active_tile = tile
            tile.clicked.connect(self.chosen.emit)
            tile.edit_clicked.connect(self.edit_requested.emit)
            self.row.addWidget(tile, 0, Qt.AlignTop)
        new = QPushButton("New group")
        new.setObjectName("tileNew")
        new.setCursor(Qt.PointingHandCursor)
        new.setIcon(icons.icon("plus", theme.CREAM, 16))
        new.setFixedSize(150, TILE_H)
        new.clicked.connect(lambda checked=False: self.new_requested.emit())
        self.row.addWidget(new, 0, Qt.AlignTop)
        self.row.addStretch(1)
        QTimer.singleShot(30, lambda: self._show_active(kept))

    def _show_active(self, kept):
        bar = self.scroll.horizontalScrollBar()
        bar.setValue(kept)
        tile = self._active_tile
        if tile is not None:
            try:
                self.scroll.ensureWidgetVisible(tile, 12, 0)
            except RuntimeError:   # la tarjeta ya se reemplazo
                pass
