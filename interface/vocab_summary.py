"""Resumen de vocabulario de la clase: PDF + texto, y el correo en el navegador.

Vive en el panel privado del docente (seccion "Resumen para Q10"). Al terminar
una clase completa se crea solo el PDF (si esta activado). Para recibirlo por
correo, un clic abre el correo nuevo en Gmail u Outlook ya escrito (con la
lista en el cuerpo) y la carpeta con el PDF para arrastrarlo.

Un navegador no deja adjuntar archivos por un enlace: por eso el PDF se
arrastra desde la carpeta. No se guarda ninguna contrasena.
"""

import logging
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

from PySide6.QtCore import QMarginsF, Qt, QUrl
from PySide6.QtGui import (
    QDesktopServices,
    QImage,
    QPageLayout,
    QPageSize,
    QPdfWriter,
    QTextDocument,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core import vocab_export as ve

log = logging.getLogger(__name__)


IMAGE_PIXELS = 300   # las imagenes se reducen a este ancho: el PDF pesa poco


def load_images(entries):
    """Las miniaturas de las palabras que tienen imagen: ({posicion: nombre},
    {nombre: QImage}). Una imagen que no se puede leer se salta."""
    names, pictures = {}, {}
    for index, entry in enumerate(entries):
        path = getattr(entry, "image_path", "") or ""
        if not path:
            continue
        image = QImage(str(path))
        if image.isNull():
            continue
        if image.width() > IMAGE_PIXELS:
            image = image.scaledToWidth(IMAGE_PIXELS, Qt.SmoothTransformation)
        name = f"word_image_{index}"
        names[index] = name
        pictures[name] = image
    return names, pictures


def write_pdf(html_text, path, pictures=None):
    """Convierte el HTML a un PDF A4 en 'path'. pictures: {nombre: QImage} de
    las imagenes que el HTML usa."""
    writer = QPdfWriter(str(path))
    writer.setPageSize(QPageSize(QPageSize.A4))
    writer.setPageMargins(QMarginsF(15, 15, 15, 15), QPageLayout.Millimeter)
    document = QTextDocument()
    for name, image in (pictures or {}).items():
        document.addResource(QTextDocument.ImageResource, QUrl(name), image)
    document.setHtml(html_text)
    document.print_(writer)


class VocabularySummary(QWidget):
    """Los controles del resumen y la logica de crearlo y enviarlo."""

    def __init__(self, settings, get_entries, say=None):
        super().__init__()
        self._settings = settings
        self._get_entries = get_entries   # funcion() -> palabras de la clase de hoy
        self._forward = say or (lambda text, error=False: None)
        self._last_pdf = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        hint = QLabel(
            "Al terminar la clase se crea un PDF con las palabras, definiciones "
            "y ejemplos de hoy, para pasarlos a Q10. «Enviar por correo» abre un "
            "correo nuevo en tu navegador con la lista escrita; adjunta el PDF "
            "arrastrándolo desde la carpeta que se abre."
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)

        row = QHBoxLayout()
        self.email_edit = QLineEdit(settings.get("summary_email"))
        self.email_edit.setPlaceholderText("Correo donde quieres recibirlo")
        self.email_edit.editingFinished.connect(self._save_email)
        row.addWidget(self.email_edit, 3)
        self.provider_combo = QComboBox()
        for value, text in ve.PROVIDERS:
            self.provider_combo.addItem(text, value)
        position = self.provider_combo.findData(settings.get("summary_webmail"))
        self.provider_combo.setCurrentIndex(max(0, position))
        self.provider_combo.currentIndexChanged.connect(self._save_provider)
        row.addWidget(self.provider_combo, 2)
        layout.addLayout(row)

        self.auto_check = QCheckBox("Crear el PDF solo al terminar la clase")
        self.auto_check.setChecked(bool(settings.get("summary_auto")))
        self.auto_check.toggled.connect(self._save_auto)
        layout.addWidget(self.auto_check)

        self.images_check = QCheckBox(
            "Incluir las imágenes de las palabras en el PDF (pesa más)"
        )
        self.images_check.setChecked(bool(settings.get("summary_images")))
        self.images_check.toggled.connect(self._save_images)
        layout.addWidget(self.images_check)

        self.folder_label = QLabel("")
        self.folder_label.setWordWrap(True)
        layout.addWidget(self.folder_label)
        self._show_folder()

        buttons = QHBoxLayout()
        for text, handler in (
            ("Crear PDF ahora", self.create_now),
            ("Enviar por correo", self.send_email),
            ("Abrir carpeta", self.open_folder),
            ("Cambiar carpeta...", self.choose_folder),
        ):
            button = QPushButton(text)
            button.clicked.connect(lambda checked=False, h=handler: h())
            buttons.addWidget(button)
        buttons.addStretch()
        layout.addLayout(buttons)

        # El resultado se ve aqui mismo, junto a los botones (el aviso general
        # del panel queda arriba, fuera de la vista)
        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        self.status_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.status_label)

    def _say(self, text, error=False):
        self.status_label.setText(text)
        self.status_label.setStyleSheet(
            "color: #7A3E00; font-weight: bold;" if error else "font-weight: bold;"
        )
        self._forward(text, error)

    # ---------- ajustes ----------

    def _save_email(self):
        text = self.email_edit.text().strip()
        email = ve.clean_email(text)
        if text and not email:
            self._say("⚠ Ese correo no parece válido.", error=True)
            return
        self._settings.set("summary_email", email)
        self._settings.save()

    def _save_provider(self, _index):
        self._settings.set("summary_webmail", self.provider_combo.currentData())
        self._settings.save()

    def _save_auto(self, checked):
        self._settings.set("summary_auto", bool(checked))
        self._settings.save()

    def _save_images(self, checked):
        self._settings.set("summary_images", bool(checked))
        self._settings.save()

    def folder(self):
        saved = self._settings.get("summary_folder")
        return Path(saved) if saved else ve.default_folder()

    def _show_folder(self):
        self.folder_label.setText(f"Carpeta: {self.folder()}")

    def choose_folder(self):
        chosen = QFileDialog.getExistingDirectory(
            self, "Carpeta de los resúmenes", str(self.folder().parent)
        )
        if not chosen:
            return
        self._settings.set("summary_folder", chosen)
        self._settings.save()
        self._show_folder()
        self._say("Carpeta guardada. Si es una carpeta sincronizada (OneDrive, "
                  "Google Drive), el PDF te aparece en tus otros equipos.")

    # ---------- crear ----------

    def create(self, day=None):
        """Crea el PDF y el texto de hoy. Devuelve la ruta del PDF, o None si no
        hay palabras o algo falló (el motivo ya se dijo al docente)."""
        entries = list(self._get_entries())
        if not entries:
            self._say("Todavía no hay palabras en la clase de hoy.")
            return None
        moment = datetime.now()
        day = day or moment.date()
        folder = self.folder()
        stem = ve.file_stem(moment)
        try:
            folder.mkdir(parents=True, exist_ok=True)
            pdf = folder / f"{stem}.pdf"
            names, pictures = ({}, {})
            if self._settings.get("summary_images"):
                names, pictures = load_images(entries)
            write_pdf(ve.build_html(entries, day, names), pdf, pictures)
            (folder / f"{stem}.txt").write_text(
                ve.build_text(entries, day), encoding="utf-8"
            )
            if not pdf.is_file() or pdf.stat().st_size == 0:
                raise OSError("el PDF quedó vacío")
        except Exception as error:   # un PDF que falla nunca debe tumbar la app
            log.exception("No se pudo crear el resumen de vocabulario")
            self._say(f"⚠ No se pudo crear el PDF: {error}", error=True)
            return None
        self._last_pdf = pdf
        extra = f", con {len(pictures)} imágenes" if pictures else ""
        self._say(f"PDF guardado: {pdf.name} ({len(entries)} palabras{extra})")
        return pdf

    def create_now(self):
        self.create()

    def class_completed(self):
        """Se llama cuando una clase termina completa."""
        if self._settings.get("summary_auto"):
            self.create()

    # ---------- abrir y enviar ----------

    def open_folder(self, select=None):
        folder = self.folder()
        try:
            folder.mkdir(parents=True, exist_ok=True)
            if select is not None and sys.platform == "win32":
                subprocess.Popen(["explorer", "/select,", str(select)])
                return
        except OSError:
            pass
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def send_email(self):
        to = ve.clean_email(self.email_edit.text())
        if not to:
            self._say("Escribe primero el correo donde quieres recibirlo.", error=True)
            return
        self._save_email()
        pdf = self.create()   # siempre con las palabras de ahora
        if pdf is None:
            return
        entries = list(self._get_entries())
        url = ve.compose_url(
            self.provider_combo.currentData(), to,
            f"Hey Cam vocabulary - {date.today():%d/%m/%Y}",
            ve.build_body(entries),
        )
        QDesktopServices.openUrl(QUrl(url))
        self.open_folder(select=pdf)
        self._say("Correo abierto en el navegador. Arrastra el PDF desde la "
                  "carpeta si quieres adjuntarlo.")
