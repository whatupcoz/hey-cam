"""La pantalla de Reward time que ven los estudiantes.

Muestra el premio (imagen, nombre y precio) y quienes pueden ganarlo. Al
sortear, un resalte dorado recorre a los candidatos cada vez mas despacio y se
detiene en el ganador (sin destellos ni particulas). Todo el texto es en
ingles. No se le puede hacer clic ni le quita el teclado a la presentacion.

Se dibuja en un lienzo de 1920x1080 que se escala a la pantalla del aula.
"""

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QWidget

from core import reward_time as rt
from core.reward_time import GAP, grid_shape, status_text
from core.rewards import image_path, price_text
from interface import icons, theme
from interface.backdrop import Backdrop
from interface.screens import classroom_screen

DESIGN_W, DESIGN_H = 1920, 1080


class RewardTimeWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.on_reveal_done = None   # funcion(): el resalte ya se detuvo en el ganador
        self.on_close_requested = None  # funcion(): un clic en el fondo difuminado
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowTransparentForInput
        )
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        # Igual que los grupos: la pantalla se ve difuminada detras, y un clic
        # en ella cierra el Reward time (el premio queda para otra vez)
        self._backdrop = Backdrop()
        self._backdrop.on_clicked = self._clicked
        self._state = None
        self._pixmap = QPixmap()
        self._highlight = None   # numero del candidato resaltado
        self._steps = []
        self._spinning = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._next_step)

    @property
    def spinning(self):
        return self._spinning

    # ---------- mostrar ----------

    def open_for(self, state, images_folder):
        """Muestra el Reward time en la pantalla del aula."""
        self._state = state
        path = image_path(images_folder, state.reward.image)
        self._pixmap = QPixmap(str(path)) if path is not None else QPixmap()
        self._highlight = None
        self._spinning = False
        self._timer.stop()
        self.setGeometry(classroom_screen().geometry())
        self._backdrop.show_over(exclude=(self,))
        self.show()
        self.raise_()
        self.update()

    def _clicked(self):
        if self.on_close_requested is not None:
            self.on_close_requested()

    def refresh(self):
        """Algo cambio en el estado (alguien salio, se entrego...): se repinta."""
        self.update()

    def close_window(self):
        self._timer.stop()
        self._spinning = False
        self._state = None
        self.hide()
        self._backdrop.hide()

    # ---------- sorteo ----------

    def spin(self, sequence):
        """Recorre la secuencia [(numero, ms)...]; termina en el ganador."""
        self._steps = list(sequence)
        self._spinning = True
        self._next_step()

    def _next_step(self):
        if not self._steps:
            self._spinning = False
            self._highlight = None
            self.update()
            if self.on_reveal_done is not None:
                self.on_reveal_done()
            return
        number, delay = self._steps.pop(0)
        self._highlight = number
        self.update()
        self._timer.start(delay)

    # ---------- dibujo ----------

    def paintEvent(self, event):
        state = self._state
        if state is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        scale = min(self.width() / DESIGN_W, self.height() / DESIGN_H)
        painter.translate(
            (self.width() - DESIGN_W * scale) / 2,
            (self.height() - DESIGN_H * scale) / 2,
        )
        painter.scale(scale, scale)

        painter.setPen(theme.color(theme.GOLD))
        painter.setFont(theme.font(1, True))
        title_font = theme.font(1, True)
        title_font.setPixelSize(68)
        painter.setFont(title_font)
        painter.drawText(QRectF(0, 50, DESIGN_W, 100), Qt.AlignCenter, "REWARD TIME")

        self._paint_prize(painter, state)
        self._paint_students(painter, state)

        winner = state.winner.name if state.winner is not None else ""
        footer = theme.font(1, True)
        footer.setPixelSize(46)
        painter.setFont(footer)
        painter.setPen(theme.color(theme.CREAM))
        painter.drawText(
            QRectF(0, 950, DESIGN_W, 90), Qt.AlignCenter,
            status_text(state, winner, self._spinning),
        )
        painter.end()

    def _paint_prize(self, painter, state):
        card = QRectF(120, 190, 700, 740)
        theme.paint_card(painter, card, fill=theme.NAVY_HOVER, border=theme.TEAL)
        art = QRectF(card.x() + 30, card.y() + 30, card.width() - 60, 460)
        if not self._pixmap.isNull():
            target = self._pixmap.size().scaled(
                int(art.width()), int(art.height()), Qt.KeepAspectRatio
            )
            x = art.x() + (art.width() - target.width()) / 2
            y = art.y() + (art.height() - target.height()) / 2
            painter.drawPixmap(
                QRectF(x, y, target.width(), target.height()), self._pixmap,
                QRectF(self._pixmap.rect()),
            )
        else:
            side = 260
            icons.paint_icon(
                painter,
                QRectF(art.center().x() - side / 2, art.center().y() - side / 2,
                       side, side),
                "gift", theme.GOLD,
            )

        painter.setPen(theme.color(theme.CREAM))
        name_font = theme.font(1, True)
        name_font.setPixelSize(54)
        painter.setFont(name_font)
        painter.drawText(
            QRectF(card.x() + 20, card.y() + 510, card.width() - 40, 90),
            Qt.AlignCenter | Qt.TextWordWrap, state.reward.name,
        )
        painter.setPen(theme.color(theme.GOLD))
        price_font = theme.font(1, True)
        price_font.setPixelSize(46)
        painter.setFont(price_font)
        painter.drawText(
            QRectF(card.x() + 20, card.y() + 620, card.width() - 40, 80),
            Qt.AlignCenter, price_text(state.reward.price),
        )

    def _paint_students(self, painter, state):
        people = state.candidates
        if state.phase == rt.DELIVERED and state.winner is not None:
            people = [state.winner]
        if not people:
            return
        cols, chip_w, chip_h = grid_shape(len(people))
        name_font = theme.font(1, False)
        name_font.setPixelSize(int(chip_h * 0.46))
        number_font = theme.font(1, True)
        number_font.setPixelSize(int(chip_h * 0.46))
        winner_number = state.winner.number if state.winner is not None else None
        revealed = state.phase in (rt.DRAWN, rt.DELIVERED) and not self._spinning

        for index, person in enumerate(people):
            row, col = divmod(index, cols)
            rect = QRectF(
                940 + col * (chip_w + GAP),
                215 + row * (chip_h + GAP),
                chip_w, chip_h,
            )
            is_winner = revealed and person.number == winner_number
            is_lit = self._spinning and person.number == self._highlight
            faded = revealed and not is_winner
            alpha = 0.3 if faded else 1.0

            painter.setBrush(theme.color(
                theme.GOLD if is_winner else theme.NAVY_HOVER, alpha
            ))
            painter.setPen(
                theme.color(theme.GOLD, 1.0) if is_lit else theme.color(theme.TEAL, alpha)
            )
            pen = painter.pen()
            pen.setWidth(6 if is_lit else 2)
            painter.setPen(pen)
            painter.drawRoundedRect(rect, 14, 14)

            text_color = theme.NAVY if is_winner else theme.CREAM
            badge = QRectF(rect.x() + 12, rect.y() + 8, chip_h - 16, chip_h - 16)
            painter.setBrush(theme.color(theme.NAVY if is_winner else theme.TEAL, alpha))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(badge)
            painter.setFont(number_font)
            painter.setPen(theme.color(theme.GOLD if is_winner else theme.CREAM, alpha))
            painter.drawText(badge, Qt.AlignCenter, str(person.number))
            painter.setFont(name_font)
            painter.setPen(theme.color(text_color, alpha))
            painter.drawText(
                QRectF(badge.right() + 16, rect.y(), rect.width() - chip_h - 24, rect.height()),
                Qt.AlignVCenter | Qt.AlignLeft, person.name,
            )
