from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizeGrip,
    QMenu,
)

from interface.microphone_widget import MicrophoneWidget
from interface.timer_widget import TimerWidget
from interface.voice_widget import VoiceWidget

STYLE = """
#root { background-color: #FAF6EC; }
#titleBar { background-color: #12263A; }
#titleLabel { color: #FAF6EC; font-size: 14px; font-weight: bold; }

#winButton, #closeButton, #pinButton, #screenButton {
    background: transparent;
    color: #FAF6EC;
    border: none;
    font-size: 16px;
    padding: 6px 14px;
}
#winButton:hover, #pinButton:hover, #screenButton:hover {
    background-color: #2A4A66;
}
#pinButton:checked { background-color: #1F8A8A; }
#closeButton:hover { background-color: #C0392B; }

#timeLabel {
    color: #12263A;
    font-size: 64px;
    font-weight: bold;
}
#primaryButton {
    background-color: #1F8A8A;
    color: #FAF6EC;
    border: none;
    border-radius: 6px;
    padding: 10px;
    font-size: 15px;
    font-weight: bold;
}
#primaryButton:hover { background-color: #187272; }
#primaryButton:disabled { background-color: #8FB9B9; }
#secondaryButton {
    background-color: #E4DDCB;
    color: #12263A;
    border: none;
    border-radius: 6px;
    padding: 8px;
    font-size: 13px;
}
#secondaryButton:hover { background-color: #D6CDB6; }
#secondaryButton:disabled { color: #9A9484; }
#presetButton {
    background-color: transparent;
    color: #12263A;
    border: 1px solid #12263A;
    border-radius: 6px;
    padding: 6px;
    font-size: 12px;
}
#presetButton:hover { background-color: #12263A; color: #FAF6EC; }
"""


class Dashboard(QWidget):
    TITLE_BAR_HEIGHT = 40

    def __init__(self):
        super().__init__()
        self.setObjectName("root")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setWindowTitle("Hey Cam")
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.resize(380, 580)
        self.setMinimumSize(340, 540)
        self.setStyleSheet(STYLE)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_title_bar())

        self.timer_widget = TimerWidget()
        layout.addWidget(self.timer_widget, 1)

        self.microphone_widget = MicrophoneWidget()
        self.voice_widget = VoiceWidget(self.microphone_widget, self.timer_widget)
        layout.addWidget(self.voice_widget)
        layout.addWidget(self.microphone_widget)

        grip_row = QHBoxLayout()
        grip_row.setContentsMargins(0, 0, 2, 2)
        grip_row.addStretch()
        grip_row.addWidget(QSizeGrip(self))
        layout.addLayout(grip_row)

    def _build_title_bar(self):
        bar = QWidget()
        bar.setObjectName("titleBar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        bar.setFixedHeight(self.TITLE_BAR_HEIGHT)

        row = QHBoxLayout(bar)
        row.setContentsMargins(12, 0, 0, 0)
        row.setSpacing(0)

        title = QLabel("Hey Cam")
        title.setObjectName("titleLabel")
        row.addWidget(title)
        row.addStretch()

        self.screen_btn = QPushButton("🖥")
        self.screen_btn.setObjectName("screenButton")
        self.screen_btn.setToolTip("Elegir pantalla")
        self.screen_btn.clicked.connect(self.show_screen_menu)
        row.addWidget(self.screen_btn)

        pin_btn = QPushButton("📌")
        pin_btn.setObjectName("pinButton")
        pin_btn.setCheckable(True)
        pin_btn.setToolTip("Mantener siempre visible")
        pin_btn.toggled.connect(self.set_always_on_top)
        row.addWidget(pin_btn)

        minimize_btn = QPushButton("–")
        minimize_btn.setObjectName("winButton")
        minimize_btn.clicked.connect(self.showMinimized)
        row.addWidget(minimize_btn)

        close_btn = QPushButton("✕")
        close_btn.setObjectName("closeButton")
        close_btn.clicked.connect(self.close)
        row.addWidget(close_btn)

        return bar

    def set_always_on_top(self, enabled):
        # Cambiar este flag oculta la ventana, por eso hay que mostrarla de nuevo
        self.setWindowFlag(Qt.WindowStaysOnTopHint, enabled)
        self.show()

    def show_screen_menu(self):
        # Se lee la lista de pantallas cada vez, por si el usuario
        # conectó o desconectó un televisor mientras la app estaba abierta
        menu = QMenu(self)
        screens = QGuiApplication.screens()
        primary = QGuiApplication.primaryScreen()
        current = self.screen()

        for number, screen in enumerate(screens, start=1):
            size = screen.size()
            label = f"Pantalla {number}"
            if screen == primary:
                label += " (principal)"
            label += f" - {size.width()}x{size.height()}"

            action = menu.addAction(label)
            action.setCheckable(True)
            action.setChecked(screen == current)
            action.triggered.connect(
                lambda checked=False, target=screen: self.move_to_screen(target)
            )

        below_button = QPoint(0, self.screen_btn.height())
        menu.exec(self.screen_btn.mapToGlobal(below_button))

    def move_to_screen(self, screen):
        # Centra la ventana en la pantalla elegida
        area = screen.availableGeometry()
        x = area.x() + (area.width() - self.width()) // 2
        y = area.y() + (area.height() - self.height()) // 2
        self.move(x, y)

    def closeEvent(self, event):
        # Suelta el micrófono y espera a los hilos de voz antes de cerrar
        self.voice_widget.shutdown()
        self.microphone_widget.shutdown()
        super().closeEvent(event)

    def mousePressEvent(self, event):
        # Arrastrar la ventana desde la barra superior
        if (
            event.button() == Qt.LeftButton
            and event.position().y() <= self.TITLE_BAR_HEIGHT
        ):
            self.windowHandle().startSystemMove()
        super().mousePressEvent(event)