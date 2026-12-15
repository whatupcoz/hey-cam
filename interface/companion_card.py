"""Tarjeta "Phone Notes" de la pagina Settings (EXPLORATORIO).

Solo presenta: un interruptor para encender las notas desde el celular, el
codigo QR con la direccion, un boton para abrir el reporte y una linea de
estado. La logica vive en ObservationsController; esta tarjeta avisa con
on_toggled(encendido) y on_report(). Los objetivos de cada clase se planean
en la pagina Class Flow (interface/objectives_card.py).

Usa los mismos nombres de estilo que las tarjetas de Settings (setCard,
setRow, setText, lbSecondary), asi que se ve igual que ellas.
"""

import io

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from interface import icons, theme
from interface.dark_widgets import Switch

QR_PX = 220


def qr_pixmap(text, size=QR_PX):
    """El QR de `text` como imagen, o None si no se puede hacer."""
    try:
        import segno   # solo se carga al encender las notas
    except ImportError:
        return None
    qr = segno.make(text, error="m")
    buffer = io.BytesIO()
    qr.save(buffer, kind="png", scale=10, border=2, dark="#0b1524", light="#ffffff")
    pixmap = QPixmap()
    if not pixmap.loadFromData(buffer.getvalue(), "PNG"):
        return None
    return pixmap.scaled(size, size, Qt.KeepAspectRatio, Qt.FastTransformation)


class CompanionCard(QFrame):
    def __init__(self):
        super().__init__()
        self.on_toggled = None   # funcion(encendido)
        self.on_report = None    # funcion()
        self._has_qr = False
        self.setObjectName("setCard")
        self.setAttribute(Qt.WA_StyledBackground, True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 18)
        layout.setSpacing(10)

        # Encabezado, igual que las otras tarjetas de Settings
        self.head_box = QWidget()
        head = QHBoxLayout(self.head_box)
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(12)
        icon = QLabel()
        icon.setPixmap(icons.icon("notebook-text", theme.TEAL_BRIGHT, 28).pixmap(28, 28))
        icon.setFixedSize(28, 28)
        head.addWidget(icon, 0, Qt.AlignTop)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        title = QLabel("Phone Notes")
        title.setObjectName("setCardTitle")
        texts.addWidget(title)
        sub = QLabel(
            "Take observation notes from your phone. Phone and computer must "
            "be on the same Wi-Fi (or your phone's hotspot)."
        )
        sub.setObjectName("setText")
        sub.setWordWrap(True)
        texts.addWidget(sub)
        head.addLayout(texts, 1)
        layout.addWidget(self.head_box)

        # A que grupo van las notas y el reporte (el activo)
        self.group_label = QLabel("")
        self.group_label.setObjectName("setRowTitle")
        self.group_label.setTextFormat(Qt.PlainText)
        layout.addWidget(self.group_label)

        # Fila con el interruptor
        row = QFrame()
        row.setObjectName("setRow")
        row.setAttribute(Qt.WA_StyledBackground, True)
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(14, 8, 16, 8)
        row_layout.setSpacing(14)
        labels = QVBoxLayout()
        labels.setSpacing(0)
        name = QLabel("Notes from your phone")
        name.setObjectName("setRowTitle")
        detail = QLabel(
            "Turn on, then scan the QR code with your phone camera. Phone and "
            "computer must be on the same Wi-Fi (or your phone's hotspot)."
        )
        detail.setObjectName("setText")
        detail.setWordWrap(True)
        labels.addWidget(name)
        labels.addWidget(detail)
        row_layout.addLayout(labels, 1)
        self.switch = Switch()
        self.switch.setFixedWidth(120)
        self.switch.setChecked(False)
        self.switch.setText("Off")
        self.switch.toggled.connect(self._toggled)
        row_layout.addWidget(self.switch)
        layout.addWidget(row)

        # QR y direccion (solo con las notas encendidas)
        self.qr = QLabel()
        self.qr.setAlignment(Qt.AlignCenter)
        self.qr.setVisible(False)
        layout.addWidget(self.qr)
        self.address = QLabel()
        self.address.setObjectName("setText")
        self.address.setAlignment(Qt.AlignCenter)
        self.address.setWordWrap(True)
        self.address.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.address.setVisible(False)
        layout.addWidget(self.address)

        # Botones y estado
        bottom = QHBoxLayout()
        bottom.setSpacing(12)
        self.qr_button = QPushButton("Hide QR")
        self.qr_button.setObjectName("lbSecondary")
        self.qr_button.setCursor(Qt.PointingHandCursor)
        self.qr_button.clicked.connect(self._flip_qr)
        self.qr_button.setVisible(False)
        bottom.addWidget(self.qr_button)
        report = QPushButton("Open today's report")
        report.setObjectName("lbSecondary")
        report.setCursor(Qt.PointingHandCursor)
        report.clicked.connect(self._report)
        bottom.addWidget(report)
        self.status = QLabel("")
        self.status.setObjectName("setText")
        self.status.setWordWrap(True)
        bottom.addWidget(self.status, 1)
        layout.addLayout(bottom)

    # ---------- avisos hacia afuera ----------

    def _toggled(self, checked):
        self.switch.setText("On" if checked else "Off")
        if self.on_toggled is not None:
            self.on_toggled(checked)

    def _report(self):
        if self.on_report is not None:
            self.on_report()

    # ---------- uso desde afuera ----------

    def set_header_visible(self, visible):
        """Oculta el titulo de la tarjeta cuando la pagina ya lo trae."""
        self.head_box.setVisible(bool(visible))

    def set_group(self, name):
        """El grupo activo: a el van las notas del celular y el reporte."""
        self.group_label.setText(f"Notes and report for: {name}" if name else "")

    def set_running(self, address):
        """Muestra el estado real: con direccion = encendido; None = apagado."""
        running = bool(address)
        self.switch.blockSignals(True)
        self.switch.setChecked(running)
        self.switch.blockSignals(False)
        self.switch.setText("On" if running else "Off")
        self._has_qr = False
        if running:
            pixmap = qr_pixmap(address)
            if pixmap is not None:
                self.qr.setPixmap(pixmap)
                self._has_qr = True
            self.address.setText(address)
        else:
            self.qr.clear()
            self.address.clear()
        self.qr.setVisible(self._has_qr)
        self.address.setVisible(running)
        self.qr_button.setVisible(self._has_qr)
        self.qr_button.setText("Hide QR")

    def _flip_qr(self):
        """Oculta o muestra el QR (por si el panel se esta proyectando)."""
        showing = not self.qr.isVisible()
        self.qr.setVisible(showing)
        self.address.setVisible(showing)
        self.qr_button.setText("Hide QR" if showing else "Show QR")

    def set_status(self, text):
        self.status.setText(text)