"""Qué opciones mostrar cuando se pide una palabra o frase por voz (sin Qt)."""


def phrase_choices(command, category_of, single_options):
    """Las opciones para confirmar lo que se pidió, como lista de (frase, tipo).
    Devuelve [] si no hace falta preguntar.

    command: el comando vocabulary.show (text, heard, heard_category, category,
        options)
    category_of(palabra) -> el tipo que ya se conoce de esa palabra ('' si no)
    single_options(palabra, oída) -> palabras parecidas, para una sola palabra
    """
    text = command.text
    heard = command.heard
    category = command.category or category_of(text)

    # Una frase nueva, oída sin lista: las mejores lecturas del reconocedor
    if command.options:
        pairs = list(command.options)
        if len(pairs) > 1:
            return pairs
        phrase, kind = pairs[0]
        if " " in phrase:
            return []  # una sola lectura y varias palabras: se muestra directo
        return [
            (word, category_of(word) or (kind if word == phrase else ""))
            for word in single_options(phrase, phrase)
        ]

    # Frases de varias palabras de la lista: solo se pregunta si la segunda
    # opinión oyó otra cosa
    if " " in text or " " in heard:
        if heard and heard != text:
            return [
                (text, category),
                (heard, command.heard_category or category_of(heard)),
            ]
        return []

    return [(word, category_of(word)) for word in single_options(text, heard)]
