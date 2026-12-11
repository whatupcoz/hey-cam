"""La pantalla de Reward time que ven los estudiantes.

Muestra el premio (imagen, nombre y precio) y quienes pueden ganarlo. Al
sortear, un resalte dorado recorre a los candidatos cada vez mas despacio y se
detiene en el ganador (sin destellos ni particulas). Todo el texto es en
ingles. No se le puede hacer clic ni le quita el teclado a la presentacion.

Se dibuja en un lienzo de 1920x1080 que se escala a la pantalla del aula.
"""

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QFontMetricsF, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from core import reward_time as rt
from core.reward_time import GAP, split_count_text, status_text, student_grid
from core.rewards import image_path, price_text
from interface import icons, theme
from interface.backdrop import Backdrop
from interface.screens import classroom_screen

DESIGN_W, DESIGN_H = 1920, 1080

# El diseno del lienzo: el panel grande, el premio a la izquierda y la lista
# de elegibles a la derecha
PANEL = QRectF(150, 175, 1620, 760)
PRIZE_CARD = QRectF(210, 290, 640, 510)
DIVIDER_X = 905
LIST_X, LIST_W = 960, 750
LIST_TOP, LIST_H = 385, 400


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

        self._paint_panel(painter)
        self._paint_prize(painter, state)
        self._paint_divider(painter)
        self._paint_students(painter, state)
        self._paint_message(painter, state)
        self._paint_header(painter)
        painter.end()

    def _font(self, pixels, bold=True):
        font = theme.font(1, bold)
        font.setPixelSize(int(pixels))
        return font

    def _pill(self, painter, rect, fill, border, width=3, alpha=1.0):
        painter.setBrush(theme.color(fill, alpha))
        pen = QPen(theme.color(border, alpha))
        pen.setWidthF(width)
        painter.setPen(pen)
        painter.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)

    def _paint_panel(self, painter):
        """El panel grande: azul marino algo translucido y un borde fino."""
        painter.setBrush(theme.color(theme.NAVY, 0.9))
        pen = QPen(theme.color(theme.TEAL_BRIGHT, 0.85))
        pen.setWidthF(3)
        painter.setPen(pen)
        painter.drawRoundedRect(PANEL, 48, 48)

    def _paint_header(self, painter):
        """La cabecera cruza el borde de arriba: parte de la tarjeta, no un
        titulo suelto."""
        rect = QRectF(DESIGN_W / 2 - 330, 110, 660, 124)
        self._pill(painter, rect, theme.NAVY, theme.TEAL_BRIGHT, 3, 1.0)
        side = 70
        icons.paint_icon(
            painter, QRectF(rect.x() + 52, rect.center().y() - side / 2, side, side),
            "ticket", theme.GOLD,
        )
        painter.setPen(theme.color("#FFFFFF"))
        painter.setFont(self._font(72))
        painter.drawText(
            QRectF(rect.x() + 130, rect.y(), rect.width() - 150, rect.height()),
            Qt.AlignVCenter | Qt.AlignLeft, "Reward Time",
        )

    def _paint_divider(self, painter):
        pen = QPen(theme.color(theme.PANEL_LINE))
        pen.setWidthF(3)
        painter.setPen(pen)
        painter.drawLine(QPointF(DIVIDER_X, 310), QPointF(DIVIDER_X, 760))

    def _paint_prize(self, painter, state):
        card = PRIZE_CARD
        painter.setBrush(theme.color(theme.PANEL_CARD))
        pen = QPen(theme.color(theme.PANEL_LINE))
        pen.setWidthF(3)
        painter.setPen(pen)
        painter.drawRoundedRect(card, 36, 36)

        art = QRectF(card.x() + 28, card.y() + 28, card.width() - 56, 290)
        if not self._pixmap.isNull():
            target = self._pixmap.size().scaled(
                int(art.width()), int(art.height()), Qt.KeepAspectRatio
            )
            frame = QRectF(
                art.x() + (art.width() - target.width()) / 2,
                art.y() + (art.height() - target.height()) / 2,
                target.width(), target.height(),
            )
            painter.save()
            clip = QPainterPath()
            clip.addRoundedRect(frame, 22, 22)
            painter.setClipPath(clip)
            painter.drawPixmap(frame, self._pixmap, QRectF(self._pixmap.rect()))
            painter.restore()
            painter.setBrush(Qt.NoBrush)
            pen = QPen(theme.color(theme.CREAM))
            pen.setWidthF(5)
            painter.setPen(pen)
            painter.drawRoundedRect(frame, 22, 22)
        else:
            side = 200
            icons.paint_icon(
                painter,
                QRectF(art.center().x() - side / 2, art.center().y() - side / 2,
                       side, side),
                "gift", theme.GOLD,
            )

        painter.setPen(theme.color(theme.CREAM))
        painter.setFont(self._font(46))
        painter.drawText(
            QRectF(card.x() + 20, card.y() + 330, card.width() - 40, 80),
            Qt.AlignCenter | Qt.TextWordWrap, state.reward.name,
        )

        # El precio: una pastilla en dorado suave con su ticket
        text = price_text(state.reward.price)
        price_font = self._font(38)
        width = QFontMetricsF(price_font).horizontalAdvance(text) + 110
        pill = QRectF(card.center().x() - width / 2, card.y() + 418, width, 62)
        painter.setBrush(theme.color(theme.GOLD, 0.16))
        pen = QPen(theme.color(theme.GOLD, 0.9))
        pen.setWidthF(2.5)
        painter.setPen(pen)
        painter.drawRoundedRect(pill, 31, 31)
        icons.paint_icon(
            painter, QRectF(pill.x() + 22, pill.center().y() - 18, 36, 36),
            "ticket", theme.GOLD,
        )
        painter.setPen(theme.color(theme.GOLD))
        painter.setFont(price_font)
        painter.drawText(
            QRectF(pill.x() + 66, pill.y(), pill.width() - 80, pill.height()),
            Qt.AlignVCenter | Qt.AlignLeft, text,
        )

    def _paint_students(self, painter, state):
        people = state.candidates
        delivered = state.phase == rt.DELIVERED and state.winner is not None
        if delivered:
            people = [state.winner]

        # La cabecera de la lista, con el total de elegibles
        head = QRectF(LIST_X, 290, LIST_W, 72)
        self._pill(painter, head, theme.PANEL_CARD, theme.PANEL_LINE, 3)
        icons.paint_icon(
            painter, QRectF(head.x() + 30, head.center().y() - 20, 40, 40),
            "users", theme.CREAM,
        )
        label = "Winner" if delivered else "Eligible Students"
        painter.setFont(self._font(40))
        painter.setPen(theme.color(theme.CREAM))
        painter.drawText(
            QRectF(head.x() + 90, head.y(), head.width() - 100, head.height()),
            Qt.AlignVCenter | Qt.AlignLeft, label,
        )
        if not delivered:
            label_w = QFontMetricsF(self._font(40)).horizontalAdvance(label)
            painter.setPen(theme.color(theme.GOLD))
            painter.drawText(
                QRectF(head.x() + 90 + label_w + 14, head.y(), 140, head.height()),
                Qt.AlignVCenter | Qt.AlignLeft, f"({len(state.candidates)})",
            )
        if not people:
            return

        cols, chip_w, chip_h = student_grid(len(people), LIST_W, LIST_H)
        number_font = self._font(chip_h * 0.40)
        name_font = self._font(chip_h * 0.46, False)
        name_metrics = QFontMetricsF(name_font)
        winner_number = state.winner.number if state.winner is not None else None
        revealed = state.phase in (rt.DRAWN, rt.DELIVERED) and not self._spinning
        # Una sola persona o pocas: la lista queda centrada en su columna
        for index, person in enumerate(people):
            row, col = divmod(index, cols)
            rect = QRectF(
                LIST_X + col * (chip_w + GAP),
                LIST_TOP + row * (chip_h + GAP),
                chip_w, chip_h,
            )
            is_winner = revealed and person.number == winner_number
            is_lit = self._spinning and person.number == self._highlight
            faded = revealed and not is_winner
            alpha = 0.3 if faded else 1.0

            painter.setBrush(theme.color(
                theme.GOLD if is_winner else theme.PANEL_CARD, alpha
            ))
            pen = QPen(
                theme.color(theme.GOLD, 1.0) if is_lit
                else theme.color(theme.TEAL, alpha)
            )
            pen.setWidthF(6 if is_lit else 2.5)
            painter.setPen(pen)
            painter.drawRoundedRect(rect, chip_h / 2, chip_h / 2)

            side = chip_h - 14
            badge = QRectF(rect.x() + 7, rect.y() + 7, side, side)
            painter.setBrush(theme.color(theme.NAVY if is_winner else theme.TEAL, alpha))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(badge)
            painter.setFont(number_font)
            painter.setPen(theme.color(theme.GOLD if is_winner else theme.CREAM, alpha))
            painter.drawText(badge, Qt.AlignCenter, str(person.number))

            text_x = badge.right() + 18
            text_w = rect.right() - text_x - 16
            name = name_metrics.elidedText(person.name, Qt.ElideRight, text_w)
            painter.setFont(name_font)
            painter.setPen(theme.color(theme.NAVY if is_winner else theme.CREAM, alpha))
            painter.drawText(
                QRectF(text_x, rect.y(), text_w, rect.height()),
                Qt.AlignVCenter | Qt.AlignLeft, name,
            )

    def _paint_message(self, painter, state):
        """El mensaje de abajo, dentro del panel. Solo la cantidad de
        elegibles va en dorado."""
        winner = state.winner.name if state.winner is not None else ""
        text = status_text(state, winner, self._spinning)
        highlight, rest = "", text
        if not self._spinning and state.phase not in (rt.DRAWN, rt.DELIVERED, rt.EMPTY):
            highlight, rest = split_count_text(text, len(state.candidates))
        font = self._font(44, False)
        bold = self._font(44, True)
        metrics, bold_metrics = QFontMetricsF(font), QFontMetricsF(bold)
        width = bold_metrics.horizontalAdvance(highlight) + metrics.horizontalAdvance(rest)
        pill = QRectF(DESIGN_W / 2 - (width + 90) / 2, 826, width + 90, 84)
        self._pill(painter, pill, theme.PANEL_CARD, theme.TEAL_BRIGHT, 3)
        x = pill.x() + 45
        painter.setFont(bold)
        painter.setPen(theme.color(theme.GOLD))
        painter.drawText(
            QRectF(x, pill.y(), width, pill.height()),
            Qt.AlignVCenter | Qt.AlignLeft, highlight,
        )
        x += bold_metrics.horizontalAdvance(highlight)
        painter.setFont(font)
        painter.setPen(theme.color(theme.CREAM))
        painter.drawText(
            QRectF(x, pill.y(), width, pill.height()),
            Qt.AlignVCenter | Qt.AlignLeft, rest,
        )
