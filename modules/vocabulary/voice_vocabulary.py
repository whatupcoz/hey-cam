from core.command_processor import clean_vocabulary_word
from core.crash_diagnostics import step
from modules.vocabulary.class_words import parse_class_entries, voice_words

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
    library_categories(): {palabra: tipo} de la biblioteca (opcional)
    apply_categories({palabra: tipo}): recibe el tipo de las palabras que lo
        tienen, para poder pedirlas con el tipo delante (opcional)
    """

    def __init__(
        self,
        store,
        library_words,
        knows,
        apply,
        library_categories=None,
        apply_categories=None,
    ):
        self._store = store
        self._library_words = library_words
        self._knows = knows
        self._apply = apply
        self._library_categories = library_categories
        self._apply_categories = apply_categories
        self.categories = {}
        self.usable = []
        self.unknown = []
        self.rejected = []
        self.model_ready = False

    def refresh(self):
        """Vuelve a calcular las palabras y las entrega. Devuelve el resumen."""
        with step("revisar palabras de voz"):
            return self._refresh()

    def _refresh(self):
        entries, self.rejected = parse_class_entries(self._store.load())
        class_words = [word for word, _ in entries]
        knows = self._knows()
        self.model_ready = knows is not None
        self.usable, self.unknown = voice_words(
            class_words, self._library_words(), knows
        )
        # El tipo de la lista de la clase manda sobre el de la biblioteca
        categories = {}
        if self._library_categories is not None:
            for word, category in self._library_categories().items():
                cleaned = clean_vocabulary_word(word)
                if cleaned and category:
                    categories[cleaned] = category
        for word, category in entries:
            if category:
                categories[word] = category
        known = set(self.usable)
        self.categories = {w: c for w, c in categories.items() if w in known}
        if self._apply_categories is not None:
            self._apply_categories(self.categories)
        self._apply(self.usable)
        return self.summary()

    def category_of(self, word):
        """El tipo de una palabra ('' si no tiene)."""
        return self.categories.get(clean_vocabulary_word(word), "")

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
            if any(":" in item for item in self.rejected):
                lines.append(
                    "El tipo va antes de los dos puntos y debe ser uno de: "
                    "noun, verb, adjective, adverb, phrasal verb, compound noun, "
                    "expression, profession (por ejemplo «phrasal verb: pick up»)."
                )
        return "\n".join(lines)
