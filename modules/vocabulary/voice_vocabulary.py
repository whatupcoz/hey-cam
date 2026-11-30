from modules.vocabulary.class_words import parse_class_words, voice_words

LIST_LIMIT = 12  # cuántas palabras se muestran en un aviso antes de decir "y N más"


def _listing(items, limit=LIST_LIMIT):
    shown = ", ".join(items[:limit])
    if len(items) > limit:
        shown += f" y {len(items) - limit} más"
    return shown


class VoiceVocabulary:
    """Mantiene al día las palabras que se pueden pedir por voz.

    Junta la lista de la clase con las palabras de la biblioteca, quita las que
    el modelo de voz no conoce y entrega el resultado a la lista de comandos.

    store: guarda el texto de la lista de la clase (load / save)
    library_words(): las palabras de la biblioteca
    knows(): la función que dice si el modelo de voz conoce una palabra, o None
        si el modelo todavía no cargó (entonces no se descarta ninguna)
    apply(palabras): recibe las palabras que se pueden pedir por voz
    """

    def __init__(self, store, library_words, knows, apply):
        self._store = store
        self._library_words = library_words
        self._knows = knows
        self._apply = apply
        self.usable = []
        self.unknown = []
        self.rejected = []
        self.model_ready = False

    def refresh(self):
        """Vuelve a calcular las palabras y las entrega. Devuelve el resumen."""
        class_words, self.rejected = parse_class_words(self._store.load())
        knows = self._knows()
        self.model_ready = knows is not None
        self.usable, self.unknown = voice_words(
            class_words, self._library_words(), knows
        )
        self._apply(self.usable)
        return self.summary()

    def save_class_text(self, text):
        """Guarda el texto de la lista de la clase y vuelve a calcular. Si no se
        puede guardar, lanza ClassWordsError."""
        self._store.save(text)
        return self.refresh()

    def load_class_text(self):
        return self._store.load()

    def summary(self):
        """Un resumen para el panel del profesor."""
        lines = []
        if not self.usable and not self.unknown:
            lines.append(
                "No hay palabras para pedir por voz. Pega la lista de la clase "
                "o guarda palabras en la biblioteca."
            )
        else:
            count = len(self.usable)
            noun = "palabra se puede" if count == 1 else "palabras se pueden"
            lines.append(f"{count} {noun} pedir por voz.")
        if not self.model_ready:
            lines.append(
                "El modelo de voz todavía está cargando: cuando termine se "
                "revisará cuáles se pueden decir."
            )
        if self.unknown:
            lines.append(
                "No se pueden decir (el modelo de voz no las conoce): "
                + _listing(self.unknown)
            )
        if self.rejected:
            lines.append(
                "Entradas que no sirven (solo letras, sin números ni acentos): "
                + _listing(self.rejected)
            )
        return "\n".join(lines)