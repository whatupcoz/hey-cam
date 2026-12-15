"""El personaje de Hands Up (SVG con tres tonos) y sus colores.

Lo usan la pantalla de Hands Up y la tarjeta de ayuda "hands up help", para
que sea exactamente el mismo dibujo.
"""

from PySide6.QtCore import QByteArray
from PySide6.QtSvg import QSvgRenderer

# Un personaje (viewBox 100 x 120): cabeza y cuerpo brillantes. {light}/{main}/{dark}
# son los tres tonos del color de cada estudiante.
CHARACTER_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 120">
<defs>
<radialGradient id="h" cx="35%" cy="28%" r="78%"><stop offset="0" stop-color="{light}"/><stop offset="0.55" stop-color="{main}"/><stop offset="1" stop-color="{dark}"/></radialGradient>
<radialGradient id="b" cx="32%" cy="30%" r="85%"><stop offset="0" stop-color="{light}"/><stop offset="0.5" stop-color="{main}"/><stop offset="1" stop-color="{dark}"/></radialGradient>
</defs>
<ellipse cx="50" cy="114" rx="34" ry="5" fill="#000000" fill-opacity="0.22"/>
<path d="M11 112 C11 77 28 61 50 61 C72 61 89 77 89 112 Q89 114.5 86.5 114.5 L13.5 114.5 Q11 114.5 11 112 Z" fill="url(#b)"/>
<ellipse cx="29" cy="82" rx="7" ry="15" transform="rotate(22 29 82)" fill="#FFFFFF" fill-opacity="0.28"/>
<ellipse cx="50" cy="60" rx="25" ry="4.5" fill="{dark}" fill-opacity="0.55"/>
<circle cx="50" cy="33" r="27" fill="url(#h)"/>
<ellipse cx="39" cy="20" rx="13" ry="7" transform="rotate(-32 39 20)" fill="#FFFFFF" fill-opacity="0.55"/>
<ellipse cx="66" cy="46" rx="6" ry="3" transform="rotate(-40 66 46)" fill="#FFFFFF" fill-opacity="0.18"/>
</svg>"""

# El primero de la cola va en dorado; los demas alternan turquesa y verde.
PALETTES = {
    "gold": ("#FFE9A6", "#F5B82E", "#C98A0B"),
    "teal": ("#9AF3E6", "#1FC8B4", "#0F8A7B"),
    "green": ("#9BEBCF", "#19C39B", "#0E8A6C"),
    "idle": ("#E4E9EE", "#A9B6C2", "#6F7F8F"),   # nadie ha levantado la mano
}


def palette_for(position):
    """Color del personaje segun su lugar en la cola (1 = el primero)."""
    if position <= 1:
        return "gold"
    return "teal" if position % 2 == 0 else "green"


_renderers = {}


def renderer(palette):
    """QSvgRenderer del personaje en esa paleta (se crea una vez)."""
    found = _renderers.get(palette)
    if found is None:
        light, main, dark = PALETTES[palette]
        svg = CHARACTER_SVG.format(light=light, main=main, dark=dark)
        found = _renderers[palette] = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    return found
