"""Dibujos de la tarjeta de celebración (ticket, copo, hielo, corona, nieve...).

Todo se dibuja con QPainter, sin imágenes. Las medidas están en un lienzo de
diseño de 960 x 560; la ventana lo escala según la pantalla. Cada función
recibe el painter ya escalado.
"""

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
)

from interface import theme

DESIGN_W = 960
DESIGN_H = 560
CARD = QRectF(100, 250, 760, 190)
PILL = QRectF(240, 212, 480, 76)
HERO_CENTER = (480, 150)     # centro del dibujo grande, en el lienzo
HERO_BOX = (300, 240)        # tamaño de su propio lienzo

NAVY = "#12263A"
CARD_FILL = QColor(14, 30, 49, 240)

# Colores por estilo
PALETTES = {
    "ticket": {
        "pill": ("#8A5CE0", "#5B38AB"), "pill_edge": "#B79CF2",
        "border": "#F5B82E", "circle": "#1FC8B4",
        "badge": ("#FFD45A", "#F2A91B"), "badge_ink": NAVY,
        "hero": ("#FFD45A", "#F0A416"), "hero_edge": "#B8780A",
        "spark": "#FFD45A",
    },
    "freeze": {
        "pill": ("#8A5CE0", "#5B38AB"), "pill_edge": "#B79CF2",
        "border": "#3DD6D0", "circle": "#3DD6D0",
        "badge": ("#E8F7FF", "#9ED8F5"), "badge_ink": NAVY,
        "hero": ("#EAF7FF", "#5BB4E8"), "hero_edge": "#5BB4E8",
        "spark": "#EAF7FF",
    },
    "unfreeze": {
        "pill": ("#22C7AD", "#12907F"), "pill_edge": "#7FE9D8",
        "border": "#3DD6D0", "circle": "#3DD6D0",
        "badge": ("#E8F7FF", "#9ED8F5"), "badge_ink": NAVY,
        "hero": ("#EAF7FF", "#5BB4E8"), "hero_edge": "#5BB4E8",
        "spark": "#7C9CF0",
    },
    "muted": {
        "pill": ("#71818F", "#4C5C6B"), "pill_edge": "#A9B7C3",
        "border": "#8FA1B2", "circle": "#8FA1B2",
        "badge": ("#D3DBE2", "#A3B0BC"), "badge_ink": NAVY,
        "hero": ("#D3DBE2", "#9AA8B5"), "hero_edge": "#5B6B7A",
        "spark": "#B8C4D0",
    },
}

CONFETTI_COLORS = ("#8A5CE0", "#1FC8B4", "#B79CF2", "#F5B82E")


def _font(pixel_size, bold=True, italic=False):
    f = QFont(theme.FONT_FAMILY)
    f.setPixelSize(int(pixel_size))
    f.setBold(bold)
    f.setItalic(italic)
    return f


def _fit_font(text, max_width, start, minimum, bold=True, italic=False):
    """La fuente más grande (entre start y minimum) en que el texto cabe."""
    size = start
    while size > minimum:
        if QFontMetrics(_font(size, bold, italic)).horizontalAdvance(text) <= max_width:
            break
        size -= 2
    return _font(size, bold, italic)


def _gradient(top, bottom, y0, y1):
    g = QLinearGradient(0, y0, 0, y1)
    g.setColorAt(0.0, QColor(top))
    g.setColorAt(1.0, QColor(bottom))
    return g


# ---------- piezas pequeñas ----------

def draw_snowflake(p, cx, cy, r, light="#EAF7FF", edge="#5BB4E8"):
    """Copo de nieve de seis brazos. Con edge=None se dibuja de un solo color."""

    def stroke(width, color):
        pen = QPen(QColor(color), width)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        for i in range(6):
            a = math.radians(90 + 60 * i)
            dx, dy = math.cos(a), -math.sin(a)
            p.drawLine(QPointF(cx, cy), QPointF(cx + dx * r, cy + dy * r))
            for frac, length in ((0.55, 0.38), (0.80, 0.24)):
                bx, by = cx + dx * r * frac, cy + dy * r * frac
                for side in (-1, 1):
                    b = a + side * math.radians(50)
                    p.drawLine(
                        QPointF(bx, by),
                        QPointF(bx + math.cos(b) * r * length, by - math.sin(b) * r * length),
                    )

    p.save()
    if edge is not None:
        stroke(r * 0.30, edge)
    stroke(r * (0.17 if edge is not None else 0.16), light)
    p.restore()


def draw_ticket(p, cx, cy, w, h, angle, body, edge, star=True, filled=True):
    """Ticket con muescas a los lados y, si star, una estrella en el centro."""
    p.save()
    p.translate(cx, cy)
    p.rotate(angle)
    rect = QRectF(-w / 2, -h / 2, w, h)
    path = QPainterPath()
    path.addRoundedRect(rect, h * 0.16, h * 0.16)
    notch = QPainterPath()
    r = h * 0.17
    notch.addEllipse(QPointF(-w / 2, 0), r, r)
    notch.addEllipse(QPointF(w / 2, 0), r, r)
    path = path.subtracted(notch)
    p.setPen(QPen(QColor(edge), max(2.0, h * 0.03)))
    p.setBrush(QBrush(_gradient(body[0], body[1], -h / 2, h / 2)) if filled else Qt.NoBrush)
    p.drawPath(path)
    if filled:
        inner = rect.adjusted(w * 0.13, h * 0.16, -w * 0.13, -h * 0.16)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(edge), max(1.6, h * 0.025)))
        p.drawRoundedRect(inner, h * 0.1, h * 0.1)
    if star:
        big, small = h * 0.24, h * 0.11
        points = []
        for i in range(10):
            a = math.radians(-90 + 36 * i)
            rad = big if i % 2 == 0 else small
            points.append(QPointF(math.cos(a) * rad, math.sin(a) * rad))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(edge))
        p.drawPolygon(QPolygonF(points))
    p.restore()


def draw_ice_cube(p, cx, cy, s):
    """Cubo de hielo que se derrite sobre un charco."""
    p.save()
    # charco
    p.setPen(QPen(QColor("#7CC4EC"), 2))
    p.setBrush(QColor("#BDE6FA"))
    p.drawEllipse(QPointF(cx, cy + s * 0.42), s * 0.62, s * 0.12)
    p.drawEllipse(QPointF(cx - s * 0.52, cy + s * 0.43), s * 0.12, s * 0.06)
    p.drawEllipse(QPointF(cx + s * 0.56, cy + s * 0.42), s * 0.07, s * 0.04)

    def pt(x, y):
        return QPointF(cx + x * s, cy + y * s)

    # lado derecho y cara de arriba
    p.setPen(QPen(QColor("#6CB8E6"), 2))
    p.setBrush(QColor("#8CCCF2"))
    p.drawPolygon(QPolygonF([pt(0.30, -0.14), pt(0.42, -0.38), pt(0.42, 0.26), pt(0.30, 0.40)]))
    p.setBrush(QColor("#E4F7FF"))
    p.drawPolygon(QPolygonF([pt(-0.36, -0.14), pt(-0.24, -0.38), pt(0.42, -0.38), pt(0.30, -0.14)]))
    # cara de enfrente
    front = QRectF(cx - 0.36 * s, cy - 0.14 * s, 0.66 * s, 0.54 * s)
    p.setBrush(QBrush(_gradient("#B4E6FC", "#6CC0F0", front.top(), front.bottom())))
    p.drawRoundedRect(front, s * 0.07, s * 0.07)
    # brillo
    pen = QPen(QColor(255, 255, 255, 200), s * 0.045)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.drawLine(pt(-0.27, -0.04), pt(-0.27, 0.22))
    p.restore()


def draw_drop(p, cx, cy, w, h, fill="#9ED8F5", edge="#5BB4E8"):
    path = QPainterPath()
    path.moveTo(cx, cy - h / 2)
    path.cubicTo(cx + w * 0.7, cy - h * 0.05, cx + w / 2, cy + h / 2, cx, cy + h / 2)
    path.cubicTo(cx - w / 2, cy + h / 2, cx - w * 0.7, cy - h * 0.05, cx, cy - h / 2)
    p.setPen(QPen(QColor(edge), 1.6))
    p.setBrush(QColor(fill))
    p.drawPath(path)


def draw_crown(p, cx, cy, w, color="#F5B82E", angle=-14):
    h = w * 0.72
    p.save()
    p.translate(cx, cy)
    p.rotate(angle)
    pts = [
        QPointF(-w / 2, h / 2), QPointF(-w / 2, -h * 0.28), QPointF(-w / 4, h * 0.05),
        QPointF(0, -h / 2), QPointF(w / 4, h * 0.05), QPointF(w / 2, -h * 0.28),
        QPointF(w / 2, h / 2),
    ]
    pen = QPen(QColor(color), 3.6)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    fill = QColor(color)
    fill.setAlpha(60)
    p.setBrush(fill)
    p.drawPolygon(QPolygonF(pts))
    p.setBrush(QColor(color))
    p.setPen(Qt.NoPen)
    for tip in (pts[1], pts[3], pts[5]):
        p.drawEllipse(QPointF(tip.x(), tip.y() - 4), 5.0, 5.0)
    p.restore()


def draw_snow_cap(p, x, y, w, flip=False):
    """Nieve acumulada en una esquina de la tarjeta (con gotas que cuelgan)."""
    k = w / 150.0
    p.save()
    p.translate(x, y)
    if flip:
        p.rotate(180)
    p.scale(k, k)
    path = QPainterPath()
    path.moveTo(0, 42)
    path.cubicTo(0, 10, 30, -6, 70, -4)
    path.cubicTo(110, -2, 135, 6, 150, 14)
    path.quadTo(146, 26, 130, 24)
    path.quadTo(118, 22, 112, 34)
    path.quadTo(108, 52, 98, 40)
    path.quadTo(94, 28, 80, 26)
    path.quadTo(60, 24, 50, 34)
    path.quadTo(44, 48, 36, 34)
    path.quadTo(30, 28, 18, 30)
    path.quadTo(4, 34, 0, 42)
    path.closeSubpath()
    p.setPen(QPen(QColor("#8CCCF2"), 2.2))
    p.setBrush(QBrush(_gradient("#FFFFFF", "#BFE6FA", -6, 52)))
    p.drawPath(path)
    p.restore()


def draw_sparks(p, cx, cy, r0, length, angles, color, width):
    """Rayitas que salen del dibujo grande (ángulos en grados, 90 = arriba)."""
    pen = QPen(QColor(color), width)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    for deg in angles:
        a = math.radians(deg)
        dx, dy = math.cos(a), -math.sin(a)
        p.drawLine(
            QPointF(cx + dx * r0, cy + dy * r0),
            QPointF(cx + dx * (r0 + length), cy + dy * (r0 + length)),
        )


# ---------- las dos capas ----------

def draw_hero(p, spec, palette):
    """El dibujo grande de arriba, con su centro en (0, 0)."""
    body, edge = palette["hero"], palette["hero_edge"]
    spark = palette["spark"]

    # sombra suave que el dibujo deja sobre la pastilla
    p.save()
    p.translate(0, 40)
    p.scale(1.0, 0.55)
    glow = QRadialGradient(QPointF(0, 0), 110)
    glow.setColorAt(0.0, QColor(0, 0, 0, 150))
    glow.setColorAt(0.6, QColor(0, 0, 0, 70))
    glow.setColorAt(1.0, QColor(0, 0, 0, 0))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(glow))
    p.drawEllipse(QPointF(0, 0), 110, 110)
    p.restore()
    if spec.hero == "ticket":
        draw_ticket(p, 0, 0, 180, 112, -12, body, edge)
        draw_sparks(p, 0, 0, 112, 26, (35, 58, 82, 102, 125, 148), spark, 4)
    elif spec.hero == "snowflake":
        draw_snowflake(p, 0, 0, 62, palette["hero"][0], palette["hero"][1])
        draw_sparks(p, 0, 0, 86, 22, (30, 50, 130, 150), spark, 4)
    else:
        draw_ice_cube(p, 0, 0, 150)
        draw_sparks(p, 0, 0, 100, 24, (40, 62, 118, 140), spark, 4)


def _pill(p, spec, palette):
    rect = PILL
    p.setPen(QPen(QColor(palette["pill_edge"]), 3))
    p.setBrush(QBrush(_gradient(palette["pill"][0], palette["pill"][1], rect.top(), rect.bottom())))
    p.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)
    text = ("\u2726 " if spec.style == "ticket" else "") + spec.label
    p.setFont(_fit_font(text, rect.width() - 70, 42, 22, bold=True, italic=True))
    p.setPen(QColor("#FFFFFF"))
    p.drawText(rect, Qt.AlignCenter, text)


def _box_shadow(p, rect, radius, dy=10, spread=26):
    """Sombra suave debajo de una forma redondeada (capas de poca opacidad)."""
    steps = 8
    p.save()
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(0, 0, 0, 18))
    for i in range(steps):
        grow = spread * (1.0 - i / float(steps))
        shadow = rect.adjusted(-grow, -grow + dy, grow, grow + dy)
        p.drawRoundedRect(shadow, radius + grow, radius + grow)
    p.restore()


def _glow(p, rect, color, radius):
    for width, alpha in ((14, 28), (9, 45), (5, 80)):
        c = QColor(color)
        c.setAlpha(alpha)
        p.setPen(QPen(c, width))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(rect, radius, radius)


def draw_card_layer(p, spec):
    """Tarjeta, pastilla, círculo, nombre, insignia y adornos de las esquinas."""
    palette = PALETTES[spec.style]
    radius = 44
    cy = CARD.center().y()

    # sombras de la tarjeta y de la pastilla
    _box_shadow(p, CARD, radius, dy=12, spread=30)
    _box_shadow(p, PILL, PILL.height() / 2, dy=7, spread=14)

    # tarjeta con brillo en el borde
    _glow(p, CARD, palette["border"], radius)
    p.setPen(QPen(QColor(palette["border"]), 3.5))
    p.setBrush(CARD_FILL)
    p.drawRoundedRect(CARD, radius, radius)

    # círculo con el número
    cx = CARD.left() + 100
    circle = QRectF(cx - 58, cy - 58, 116, 116)
    p.setPen(QPen(QColor(palette["circle"]), 6))
    p.setBrush(QColor(10, 22, 36, 200))
    p.drawEllipse(circle)
    p.setFont(_fit_font(spec.rank_text, 88, 48, 26))
    p.setPen(QColor("#FFFFFF"))
    p.drawText(circle, Qt.AlignCenter, spec.rank_text)
    if spec.crown:
        draw_crown(p, cx - 26, cy - 62, 62)

    # separadores
    sep = QColor(255, 255, 255, 90)
    p.setPen(QPen(sep, 2))
    for x in (CARD.left() + 190, CARD.left() + 540):
        p.drawLine(QPointF(x, cy - 48), QPointF(x, cy + 48))

    # nombre
    name_rect = QRectF(CARD.left() + 210, cy - 45, 310, 90)
    font = _fit_font(spec.name, name_rect.width(), 56, 26)
    p.setFont(font)
    p.setPen(QColor("#FFFFFF"))
    text = QFontMetrics(font).elidedText(spec.name, Qt.ElideRight, int(name_rect.width()))
    p.drawText(name_rect, Qt.AlignCenter, text)

    # insignia con el icono y el +1 / \u22121
    badge = QRectF(CARD.left() + 560, cy - 40, 180, 80)
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(_gradient(palette["badge"][0], palette["badge"][1], badge.top(), badge.bottom())))
    p.drawRoundedRect(badge, 30, 30)
    ink = palette["badge_ink"]
    icon_x, icon_y = badge.left() + 44, badge.center().y()
    if spec.badge_icon == "ticket":
        draw_ticket(p, icon_x, icon_y, 54, 34, -14, None, ink, star=False, filled=False)
    else:
        draw_snowflake(p, icon_x, icon_y, 22, ink, None)
    p.setFont(_fit_font(spec.amount_text, 84, 52, 28))
    p.setPen(QColor(ink))
    p.drawText(QRectF(badge.left() + 74, badge.top(), 100, badge.height()), Qt.AlignCenter, spec.amount_text)

    # adornos de hielo
    if spec.snow:
        draw_snow_cap(p, CARD.left() - 14, CARD.top() - 4, 150)
        draw_snow_cap(p, CARD.right() + 14, CARD.bottom() + 4, 120, flip=True)
    if spec.drops:
        draw_drop(p, CARD.right() - 80, CARD.bottom() + 26, 20, 30)
        draw_drop(p, CARD.right() - 50, CARD.bottom() + 12, 20, 30)

    # la pastilla va encima del borde de la tarjeta
    _pill(p, spec, palette)
