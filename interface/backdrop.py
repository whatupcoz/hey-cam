from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication, QWidget

from core.backdrop_math import blur_sizes
from interface.screens import classroom_screen

TINT = QColor(10, 22, 36, 150)   # azul oscuro encima de la foto, para que resalten los equipos
FADE_MS = 220                    # lo que tarda en aparecer


def make_blurred(shot):
    """La foto de la pantalla, difuminada y oscurecida (una QImage)."""
    image = shot.convertToFormat(QImage.Format.Format_RGB32)
    small, steps = blur_sizes(image.width(), image.height())
    image = image.scaled(
        small[0], small[1], Qt.IgnoreAspectRatio, Qt.SmoothTransformation
    )
    for width, height in steps:
        image = image.scaled(
            width, height, Qt.IgnoreAspectRatio, Qt.SmoothTransformation
        )
    painter = QPainter(image)
    painter.fillRect(image.rect(), TINT)
    painter.end()
    return image


class Backdrop(QWidget):
    """Una foto difuminada de la pantalla del aula, a pantalla completa, que se
    ve detrás de los grupos para que los estudiantes se fijen en los equipos.

    Es una foto fija, tomada cuando aparece: no se actualiza. Un clic en ella
    llama a on_clicked (cerrar los grupos). Los avisos pequeños de Hey Cam (la
    insignia, el timer...) se vuelven a poner por encima, nítidos.
    """

    def __init__(self, click_through=False):
        """click_through: los clics pasan a lo que hay debajo (para la lista de
        palabras, que no debe estorbar a la presentación)."""
        super().__init__()
        self.on_clicked = None
        self._image = None
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setWindowTitle("Hey Cam - Backdrop")
        flags = Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        if click_through:
            flags |= Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus
        self.setWindowFlags(flags)
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(FADE_MS)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.setEasingCurve(QEasingCurve.OutCubic)

    def show_over(self, exclude=()):
        """Toma la foto (si todavía no está visible) y la muestra. Devuelve
        False si no se pudo; entonces los grupos se ven como siempre."""
        if not self.isVisible():
            screen = classroom_screen()
            try:
                shot = screen.grabWindow(0).toImage()
                if shot.isNull():
                    return False
                self._image = make_blurred(shot)
            except Exception:
                return False
            self.setGeometry(screen.geometry())
            self.setWindowOpacity(0.0)
            self.show()
            self._fade.start()
        self._raise_overlays(exclude)
        return True

    def _raise_overlays(self, exclude):
        """Vuelve a poner encima las ventanas pequeñas siempre visibles de la
        pantalla del aula (insignia, timer...), para que no queden tapadas."""
        area = self.geometry()
        for widget in QApplication.topLevelWidgets():
            if widget is self or any(widget is other for other in exclude):
                continue
            if not widget.isVisible():
                continue
            if not (widget.windowFlags() & Qt.WindowStaysOnTopHint):
                continue
            if not area.intersects(widget.frameGeometry()):
                continue
            widget.raise_()

    def hideEvent(self, event):
        self._fade.stop()
        self._image = None  # libera la foto
        super().hideEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        if self._image is not None:
            painter.drawImage(self.rect(), self._image)
        else:
            painter.fillRect(self.rect(), QColor("#12263A"))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.on_clicked is not None:
            self.on_clicked()
