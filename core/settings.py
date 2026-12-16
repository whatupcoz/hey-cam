import copy
import json
import os
from pathlib import Path

from core.group_timeline import CHOICES, DEFAULT_CHOICE

DEFAULTS = {
    "microphone": "",        # nombre del micrófono; vacío = el primero de la lista
    "always_on_top": False,
    "classroom_screen": "",  # pantalla donde se proyecta (mensajes, marcador, grupos)
    "vocabulary_widget": None,  # dónde dejó el profesor el widget de vocabulario
    "sound_enabled": True,
    "show_timer_to_students": True,       # Display Settings
    "show_vocabulary_to_students": True,  # Display Settings
    "show_class_flow_to_students": False,  # Display Settings
    "show_hands_up_to_students": True,    # Display Settings
    "vocabulary_confirmation": "medium",  # palabras parecidas: off, low, medium, high
    "groups_animation": DEFAULT_CHOICE,   # animación de los grupos: random, deal o slide
    "summary_email": "",     # correo donde llega el resumen de vocabulario
    "summary_webmail": "gmail",   # correo en el navegador: gmail u outlook
    "summary_folder": "",    # carpeta de los resumenes; vacio = Documentos\\HeyCam\\Vocabulary
    "summary_auto": True,    # crear el PDF solo al terminar la clase
    "summary_images": False,  # incluir las imagenes de las palabras en el PDF
    "compact": False,        # modo compacto: solo se ven los números
    "hands_up_camera": 0,    # camara de Hands Up (0 = la primera); empieza siempre apagada
    "window": {"x": None, "y": None, "width": 380, "height": 580},
    # ventana del seguimiento: si estaba abierta, si estaba desplegada y dónde
    "tracker": {"visible": False, "expanded": False, "x": None, "y": None},
}


def default_settings_path():
    """Carpeta de datos del usuario en Windows, separada del código."""
    appdata = os.environ.get("APPDATA")
    base = Path(appdata) if appdata else Path.home()
    return base / "HeyCam" / "settings.json"


def _is_int(value):
    # En Python, True y False también cuentan como números: se excluyen
    return isinstance(value, int) and not isinstance(value, bool)


def _clean_window(saved):
    """Se queda solo con valores de ventana válidos."""
    window = copy.deepcopy(DEFAULTS["window"])
    if not isinstance(saved, dict):
        return window
    for key in ("x", "y"):
        if key in saved and (saved[key] is None or _is_int(saved[key])):
            window[key] = saved[key]
    for key in ("width", "height"):
        if _is_int(saved.get(key)) and saved[key] > 0:
            window[key] = saved[key]
    return window


def _clean_tracker(saved):
    """Se queda solo con valores válidos del estado del seguimiento."""
    tracker = copy.deepcopy(DEFAULTS["tracker"])
    if not isinstance(saved, dict):
        return tracker
    for key in ("visible", "expanded"):
        if isinstance(saved.get(key), bool):
            tracker[key] = saved[key]
    for key in ("x", "y"):
        if key in saved and (saved[key] is None or _is_int(saved[key])):
            tracker[key] = saved[key]
    return tracker


class Settings:
    """Preferencias de Hey Cam guardadas en un archivo JSON."""

    def __init__(self, path=None):
        self.path = Path(path) if path is not None else default_settings_path()
        self.data = copy.deepcopy(DEFAULTS)
        self.problem = None  # mensaje si no se pudo leer o guardar

    def load(self):
        """Lee el archivo. Si falta o está dañado, usa los valores por defecto."""
        self.data = copy.deepcopy(DEFAULTS)
        self.problem = None

        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return  # primera vez: se usan los valores por defecto
        except OSError as error:
            self.problem = f"No se pudo leer la configuración: {error}"
            return

        try:
            saved = json.loads(text)
        except json.JSONDecodeError:
            saved = None
        if not isinstance(saved, dict):
            self.problem = (
                "El archivo de configuración está dañado; "
                "se usan los valores por defecto."
            )
            return

        if isinstance(saved.get("microphone"), str):
            self.data["microphone"] = saved["microphone"]
        if isinstance(saved.get("classroom_screen"), str):
            self.data["classroom_screen"] = saved["classroom_screen"]

        widget = saved.get("vocabulary_widget")
        if isinstance(widget, dict) and all(
            isinstance(widget.get(name), (int, float))
            and not isinstance(widget.get(name), bool)
            for name in ("cx", "top")
        ):
            self.data["vocabulary_widget"] = {
                "cx": float(widget["cx"]),
                "top": float(widget["top"]),
            }
            
        for key in (
            "always_on_top",
            "sound_enabled",
            "compact",
            "show_timer_to_students",
            "show_vocabulary_to_students",
            "show_class_flow_to_students",
            "show_hands_up_to_students",
            "summary_auto",
            "summary_images",
        ):
            if isinstance(saved.get(key), bool):
                self.data[key] = saved[key]
        if _is_int(saved.get("hands_up_camera")) and 0 <= saved["hands_up_camera"] <= 9:
            self.data["hands_up_camera"] = saved["hands_up_camera"]
        for key in ("summary_email", "summary_folder"):
            if isinstance(saved.get(key), str):
                self.data[key] = saved[key].strip()
        if saved.get("summary_webmail") in ("gmail", "outlook"):
            self.data["summary_webmail"] = saved["summary_webmail"]
        if saved.get("vocabulary_confirmation") in ("off", "low", "medium", "high"):
            self.data["vocabulary_confirmation"] = saved["vocabulary_confirmation"]
        if saved.get("groups_animation") in CHOICES:
            self.data["groups_animation"] = saved["groups_animation"]
        self.data["window"] = _clean_window(saved.get("window"))
        self.data["tracker"] = _clean_tracker(saved.get("tracker"))

    def save(self):
        """Guarda la configuración. Devuelve True si salió bien."""
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            # Se escribe primero en un archivo temporal y luego se reemplaza,
            # para que un corte a mitad del guardado no deje el archivo roto
            temp = self.path.with_name(self.path.name + ".tmp")
            temp.write_text(
                json.dumps(self.data, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
            os.replace(temp, self.path)
        except OSError as error:
            self.problem = f"No se pudo guardar la configuración: {error}"
            return False
        return True

    def get(self, key):
        return copy.deepcopy(self.data[key])

    def set(self, key, value):
        if key not in DEFAULTS:
            raise KeyError(f"Opción desconocida: {key}")
        self.data[key] = copy.deepcopy(value)