"""Carga la tipografia de Hey Cam (Nunito) y la pone como letra de toda la app.

Si los archivos faltan o no cargan, se queda la letra de Windows (Segoe UI) y la
app funciona igual: una tipografia nunca debe impedir que Hey Cam abra.
"""

import logging

from PySide6.QtGui import QFontDatabase

from core import fonts
from interface import theme

log = logging.getLogger(__name__)


def install_fonts(app):
    """Carga las letras y las deja como letra de la app. Devuelve el nombre de
    la familia que quedo en uso."""
    try:
        loaded = False
        for path in fonts.font_files():
            font_id = QFontDatabase.addApplicationFont(str(path))
            if font_id < 0:
                log.warning("No se pudo cargar la letra %s", path.name)
                continue
            if fonts.FAMILY in QFontDatabase.applicationFontFamilies(font_id):
                loaded = True
        if loaded:
            theme.FONT_FAMILY = fonts.FAMILY
            font = app.font()
            font.setFamily(fonts.FAMILY)
            app.setFont(font)
            return fonts.FAMILY
    except Exception:  # la letra nunca debe tumbar la app
        log.exception("No se pudo preparar la tipografia")
    theme.FONT_FAMILY = fonts.FALLBACK_FAMILY
    return fonts.FALLBACK_FAMILY
