"""Ventana pequena con el QR de Phone Notes para escanear antes de empezar la
clase. Se cierra sola cuando el celular se conecta.

Solo presenta: la direccion y el estado llegan por funciones.
"""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout

from interface import theme
from interface.companion_card import qr_pixmap
from interface.leaderboard_page import LEADERBOARD_STYLE

STYLE = LEADERBOARD_STYLE + f"""
QDialog {{ background-color: {theme.NAVY}; }}
QLabel {{ color: {theme.CREAM}; background: transparent; font-size: 14px; }}
QLabel#phoneTitle {{ font-size: 20px; font-weight: bold; }}
QLabel#phoneHint {{ color: {theme.MUTED}; font-size: 13px; }}
QLabel#phoneStatus {{ color: {theme.GOLD}; font-size: 15px; font-weight: bold; }}
QLabel#phoneStatus[connected="true"] {{ color: {theme.GREEN}; }}
"""

CLOSE_DELAY_MS = 800


class PhoneNotesPopup(QDialog):
    def __init__(self, address, status, parent=None):
        """address: texto de la direccion; status: funcion() -> 'connected' u
        otra cosa (todavia esperando)."""
        super().__init__(parent)
        self._status = status
        self.setWindowTitle("Phone Notes")
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setStyleSheet(STYLE)
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignHCenter)

        title = QLabel("Phone Notes")
        title.setObjectName("phoneTitle")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        self.hint = QLabel(
            "Scan this code with your phone camera. Phone and computer must "
            "be on the same Wi-Fi (or your phone's hotspot)."
        )
        self.hint.setObjectName("phoneHint")
        self.hint.setWordWrap(True)
        self.hint.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.hint)

        self.qr = QLabel()
        self.qr.setAlignment(Qt.AlignCenter)
        pixmap = qr_pixmap(address) if address else None
        if pixmap is not None:
            self.qr.setPixmap(pixmap)
        else:
            self.qr.setText(address or "")
            self.qr.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.qr)

        self.status_label = QLabel("")
        self.status_label.setObjectName("phoneStatus")
        self.status_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.status_label)

        close = QPushButton("Close")
        close.setObjectName("lbSecondary")
        close.setCursor(Qt.PointingHandCursor)
        close.setAutoDefault(False)
        close.clicked.connect(self.accept)
        layout.addWidget(close, 0, Qt.AlignHCenter)

        self._was_connected = self._connected()
        self._show_status()
        self._timer = QTimer(self)
        self._timer.setInterval(700)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def _connected(self):
        try:
            return self._status() == "connected"
        except Exception:
            return False

    def _show_status(self):
        connected = self._connected()
        if connected:
            self.status_label.setText("✓ Phone connected")
            self.hint.setText("You are ready. You can close this window.")
        else:
            self.status_label.setText("Waiting for your phone…")
        self.status_label.setProperty("connected", connected)
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)

    def _tick(self):
        connected = self._connected()
        self._show_status()
        if connected and not self._was_connected:
            # Se acaba de conectar: se ve el aviso un instante y se cierra
            self._timer.stop()
            QTimer.singleShot(CLOSE_DELAY_MS, self.accept)
        self._was_connected = connected
