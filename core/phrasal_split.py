"""Separa «workout» en «work out» cuando se pidió un phrasal verb (sin Qt).

El modelo de voz conoce palabras como «workout» (un sustantivo) y las prefiere
a las dos palabras sueltas «work out». Si el profesor dijo «phrasal verb work
out» y el reconocedor oyó «workout», lo que quiso decir son dos palabras.
Solo se separa si la primera parte es un verbo común y la segunda una
partícula, para no romper palabras como «about» o «without»."""

PARTICLES = (
    "through", "around", "across", "along", "apart", "ahead", "away", "after",
    "about", "down", "over", "back", "into", "out", "off", "up", "on", "in",
)

BASE_VERBS = frozenset(
    """
    act add ask back blow break bring build burn calm carry catch charge check
    cheer clean clear close come cool count cut dress drive drop eat end face
    fall figure fill find fix fold get give go grow hand hang head help hold
    hurry join jump keep kick knock lay lead leave let lie line link live lock
    log look make mess mix move open pass pay pick point pull push put read ring
    run save see sell send set settle shake shop shout show shut sign sit slip
    slow sort speak split stand start stay step stick switch take talk tear
    tell think throw tidy touch track try turn wake wash wear wind wipe work
    write zoom
    """.split()
)


def split_phrasal(word):
    """«workout» -> «work out». Si no es verbo + partícula, devuelve la palabra
    igual."""
    text = str(word).strip().lower()
    if " " in text:
        return text
    for particle in PARTICLES:
        if text.endswith(particle):
            stem = text[: -len(particle)]
            if stem in BASE_VERBS:
                return f"{stem} {particle}"
    return text
