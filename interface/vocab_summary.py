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
from interface import icons, theme
from interface.dark_widgets import CheckBox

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

    def __init__(self, settings, get_entries, say=None, get_group=None):
        super().__init__()
        self._get_group = get_group or (lambda: "")   # el grupo de la clase
        self._settings = settings
        self._get_entries = get_entries   # funcion() -> palabras de la clase de hoy
        self._forward = say or (lambda text, error=False: None)
        self._last_pdf = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        hint = QLabel(
            "At the end of class a PDF is created with today's words, "
            "definitions and examples, ready for Q10. “Send by email” opens a "
            "new email in your browser with the list already written; attach "
            "the PDF by dragging it from the folder that opens."
        )
        hint.setObjectName("info")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        row = QHBoxLayout()
        row.setSpacing(10)
        self.email_edit = QLineEdit(settings.get("summary_email"))
        self.email_edit.setPlaceholderText("Email where you want to receive it")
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

        self.auto_check = CheckBox("Create the PDF automatically at the end of class")
        self.auto_check.setChecked(bool(settings.get("summary_auto")))
        self.auto_check.toggled.connect(self._save_auto)
        layout.addWidget(self.auto_check)

        self.images_check = CheckBox("Include word images in the PDF (larger file)")
        self.images_check.setChecked(bool(settings.get("summary_images")))
        self.images_check.toggled.connect(self._save_images)
        layout.addWidget(self.images_check)

        folder_row = QHBoxLayout()
        folder_row.setSpacing(10)
        title = QLabel("Save location")
        title.setObjectName("section")
        folder_row.addWidget(title)
        self.folder_label = QLabel("")
        self.folder_label.setObjectName("chip")
        self.folder_label.setWordWrap(True)
        self.folder_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        folder_row.addWidget(self.folder_label, 1)
        layout.addLayout(folder_row)
        self._show_folder()

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        for text, icon_name, handler, primary in (
            ("Generate PDF", "file-text", self.create_now, True),
            ("Send by email", "mail", self.send_email, False),
            ("Open folder", "folder", self.open_folder, False),
            ("Change folder...", "folder", self.choose_folder, False),
        ):
            button = QPushButton(text)
            button.setObjectName("lbPrimary" if primary else "lbSecondary")
            button.setCursor(Qt.PointingHandCursor)
            button.setIcon(icons.icon(icon_name, theme.CREAM, 16))
            button.clicked.connect(lambda checked=False, h=handler: h())
            buttons.addWidget(button)
        buttons.addStretch()
        layout.addLayout(buttons)

        # El resultado se ve aqui mismo, junto a los botones
        self.status_label = QLabel("")
        self.status_label.setObjectName("message")
        self.status_label.setWordWrap(True)
        self.status_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.status_label.hide()
        layout.addWidget(self.status_label)

    def _say(self, text, error=False):
        self.status_label.setText(text)
        self.status_label.setProperty("error", bool(error))
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)
        self.status_label.show()
        self._forward(text, error)

    # ---------- ajustes ----------

    def _save_email(self):
        text = self.email_edit.text().strip()
        email = ve.clean_email(text)
        if text and not email:
            self._say("⚠ That email does not look valid.", error=True)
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
        self.folder_label.setText(str(self.folder()))

    def choose_folder(self):
        chosen = QFileDialog.getExistingDirectory(
            self, "Summaries folder", str(self.folder().parent)
        )
        if not chosen:
            return
        self._settings.set("summary_folder", chosen)
        self._settings.save()
        self._show_folder()
        self._say("Folder saved. If it is a synced folder (OneDrive, Google "
                  "Drive), the PDF shows up on your other computers.")

    # ---------- crear ----------

    def create(self, day=None):
        """Crea el PDF y el texto de hoy. Devuelve la ruta del PDF, o None si no
        hay palabras o algo falló (el motivo ya se dijo al docente)."""
        entries = list(self._get_entries())
        if not entries:
            self._say("There are no words in today's class yet.")
            return None
        moment = datetime.now()
        day = day or moment.date()
        folder = self.folder()
        group = self._group()
        stem = ve.file_stem(moment, group)
        try:
            folder.mkdir(parents=True, exist_ok=True)
            pdf = folder / f"{stem}.pdf"
            names, pictures = ({}, {})
            if self._settings.get("summary_images"):
                names, pictures = load_images(entries)
            write_pdf(ve.build_html(entries, day, names, group), pdf, pictures)
            (folder / f"{stem}.txt").write_text(
                ve.build_text(entries, day, group), encoding="utf-8"
            )
            if not pdf.is_file() or pdf.stat().st_size == 0:
                raise OSError("el PDF quedó vacío")
        except Exception as error:   # un PDF que falla nunca debe tumbar la app
            log.exception("No se pudo crear el resumen de vocabulario")
            self._say(f"⚠ The PDF could not be created: {error}", error=True)
            return None
        self._last_pdf = pdf
        extra = f", with {len(pictures)} images" if pictures else ""
        self._say(f"PDF saved: {pdf.name} ({len(entries)} words{extra})")
        return pdf

    def _group(self):
        try:
            return str(self._get_group() or "")
        except Exception:
            return ""

    def word_count(self):
        """Cuantas palabras tiene la clase de hoy (0 si no se puede saber)."""
        try:
            return len(list(self._get_entries()))
        except Exception:
            return 0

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

    def _subject(self):
        group = self._group()
        label = f" - {group}" if group else ""
        return f"Hey Cam vocabulary{label} - {date.today():%d/%m/%Y}"

    def send_email(self, open_folder=True, subject=None):
        to = ve.clean_email(self.email_edit.text())
        if not to:
            self._say("Type the email where you want to receive it first.", error=True)
            return
        self._save_email()
        pdf = self.create()   # siempre con las palabras de ahora
        if pdf is None:
            return
        entries = list(self._get_entries())
        url = ve.compose_url(
            self.provider_combo.currentData(), to,
            subject or self._subject(),
            ve.build_body(entries, group=self._group()),
        )
        QDesktopServices.openUrl(QUrl(url))
        if open_folder:
            self.open_folder(select=pdf)
            self._say("Email opened in the browser. Drag the PDF from the folder "
                  "if you want to attach it.")
        return pdf