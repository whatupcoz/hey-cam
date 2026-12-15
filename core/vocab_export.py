"""El resumen de vocabulario de una clase: texto, HTML para el PDF y el enlace
para escribir el correo en el navegador.

Logica pura, sin pantalla. Solo lleva palabra, tipo, definicion y ejemplo
(sin imagenes: asi el PDF pesa poco y no hay nada con licencia de otros).
"""

import html
import re
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote

from core.professions import profession_title

MAX_BODY_CHARS = 1500   # lo que cabe en el cuerpo del correo sin que el enlace sea enorme
PROVIDERS = (("gmail", "Gmail"), ("outlook", "Outlook (Microsoft 365)"))
EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def valid_provider(value):
    return value if value in dict(PROVIDERS) else "gmail"


def clean_email(text):
    """El correo sin espacios si parece valido; si no, ''."""
    text = str(text or "").strip()
    return text if EMAIL_PATTERN.fullmatch(text) else ""


FORBIDDEN_IN_NAMES = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_name(text):
    """El texto sin los caracteres que Windows no deja en un nombre de archivo."""
    return re.sub(r"\s+", " ", FORBIDDEN_IN_NAMES.sub("-", str(text or ""))).strip(" .-")


def file_stem(moment=None, group=""):
    """El nombre base de los archivos: 'Vocabulary TA2.1 9-00 AM 2026-12-11 1123'
    (grupo, fecha y hora, para que cada resumen sea un archivo aparte y nunca
    se reemplace uno que esta abierto o que ya enviaste)."""
    moment = moment or datetime.now()
    label = safe_name(group)
    middle = f" {label}" if label else ""
    return f"Vocabulary{middle} {moment:%Y-%m-%d %H%M}"


def default_folder():
    """Documentos\\HeyCam\\Vocabulary dentro de la carpeta del usuario."""
    return Path.home() / "Documents" / "HeyCam" / "Vocabulary"


def entry_fields(entry):
    """(palabra, tipo, titulo, definicion, ejemplo) de una palabra de la clase."""
    category = getattr(entry, "category", "") or ""
    title = profession_title(entry.word, category) if category == "profession" else ""
    if title.lower() == entry.word.lower():
        title = ""
    return (entry.word, category, title, entry.definition or "", entry.example or "")


def _entry_text(entry):
    word, category, title, definition, example = entry_fields(entry)
    head = word + (f" ({category})" if category else "")
    lines = [head]
    if title:
        lines.append(f"  Title: {title}")
    if definition:
        lines.append(f"  Definition: {definition}")
    if example:
        lines.append(f"  Example: {example}")
    return "\n".join(lines)


def heading_text(day=None, group=""):
    group = str(group or "").strip()
    label = f" - {group}" if group else ""
    return f"Vocabulary{label} - {(day or date.today()):%d/%m/%Y}"


def build_text(entries, day=None, group=""):
    """Todo el resumen como texto simple (para pegar en Q10)."""
    parts = [heading_text(day, group)]
    parts.extend(_entry_text(e) for e in entries)
    return "\n\n".join(parts) + "\n"


def build_body(entries, day=None, limit=MAX_BODY_CHARS, group=""):
    """El cuerpo del correo: la lista en texto, recortada para que el enlace no
    sea enorme; si no cabe todo, avisa que el resto esta en el PDF."""
    chosen, size = [], 0
    for entry in entries:
        block = _entry_text(entry)
        if chosen and size + len(block) + 2 > limit:
            chosen.append("... (the rest is in the PDF)")
            break
        chosen.append(block)
        size += len(block) + 2
    return "\n\n".join([heading_text(day, group)] + chosen) + "\n"


IMAGE_WIDTH = 130   # ancho de la miniatura en el PDF (px del documento)


def _html_block(entry):
    """Palabra, tipo, titulo, definicion y ejemplo como parrafos HTML."""
    esc = html.escape
    word, category, title, definition, example = entry_fields(entry)
    head = f"<span style=\"font-size:14pt; font-weight:bold;\">{esc(word)}</span>"
    if category:
        head += f" <span style=\"color:#5C6B7A;\">({esc(category)})</span>"
    out = [f"<p style=\"margin:0;\">{head}</p>"]
    if title:
        out.append(f"<p style=\"margin:2px 0;\"><b>Title:</b> {esc(title)}</p>")
    if definition:
        out.append(f"<p style=\"margin:2px 0;\"><b>Definition:</b> {esc(definition)}</p>")
    if example:
        out.append(f"<p style=\"margin:2px 0;\"><b>Example:</b> {esc(example)}</p>")
    return "".join(out)


def build_html(entries, day=None, images=None, group=""):
    """El resumen como HTML sencillo, que Qt convierte a PDF.

    images: {posicion de la palabra: nombre del recurso de imagen}. Las palabras
    que estan ahi llevan su miniatura a la izquierda; las demas, solo texto."""
    images = images or {}
    esc = html.escape
    out = [
        "<html><body style=\"font-family:'Segoe UI',Arial,sans-serif; "
        "color:#12263A; font-size:11pt;\">",
        f"<h1 style=\"font-size:20pt; margin-bottom:2px;\">{esc(heading_text(day, group))}</h1>",
        f"<p style=\"color:#5C6B7A;\">{len(entries)} words from today's class</p>",
        "<hr/>",
    ]
    for index, entry in enumerate(entries):
        block = _html_block(entry)
        if index in images:
            out.append(
                "<table width=\"100%\" cellspacing=\"0\" cellpadding=\"6\" "
                "style=\"margin-top:10px;\"><tr>"
                f"<td width=\"{IMAGE_WIDTH + 12}\" valign=\"top\">"
                f"<img src=\"{esc(images[index])}\" width=\"{IMAGE_WIDTH}\"/></td>"
                f"<td valign=\"middle\">{block}</td></tr></table>"
            )
        else:
            out.append(f"<div style=\"margin-top:14px;\">{block}</div>")
    out.append("</body></html>")
    return "".join(out)


def compose_url(provider, to, subject, body=""):
    """El enlace que abre el correo nuevo ya escrito, en el navegador."""
    to, subject, body = quote(to), quote(subject), quote(body)
    if valid_provider(provider) == "outlook":
        return (
            "https://outlook.office.com/mail/deeplink/compose"
            f"?to={to}&subject={subject}&body={body}"
        )
    return (
        "https://mail.google.com/mail/?view=cm&fs=1"
        f"&to={to}&su={subject}&body={body}"
    )
