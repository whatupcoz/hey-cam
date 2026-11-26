# Hey Cam

**Your classroom. Your tools. One voice.**

Asistente de aula para Windows controlado por voz. Funciona sin internet y se usa junto a PowerPoint y otras herramientas de clase.

## Estado actual

- Dashboard flotante: mover, redimensionar, minimizar, siempre visible (📌) y elegir pantalla (🖥)
- Timer completo: presets, ajuste en minutos y segundos, duración personalizada y aviso al terminar (parpadeo y sonido opcional)
- Micrófono: selección por nombre y medidor de nivel
- Comandos de voz del timer con **F8**, que funciona desde cualquier ventana (también con PowerPoint en pantalla completa)
- Activación por voz opcional (apagada por defecto): di la frase, espera el pitido y di un comando
- La configuración se recuerda entre sesiones (micrófono, posición y tamaño de la ventana, siempre visible y sonido)

Todavía no hecho: marcador de equipos, biblioteca de vocabulario, agrupación inteligente y empaquetado como ejecutable.

## Requisitos

- Windows 11
- Python 3.13 (versión con la que se ha probado)
- Un micrófono (se ha probado con un HyperX SoloCast)

## Instalación

```
git clone https://github.com/whatupcoz/hey-cam.git
cd hey-cam
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
```

### Modelo de voz para los comandos (no está en el repositorio)

1. Descarga `vosk-model-small-en-us-0.15` desde https://alphacephei.com/vosk/models
2. Extrae el contenido para que quede en `models\vosk-model-small-en-us-0.15`
3. Comprueba que `am`, `conf`, `graph` e `ivector` estén **directamente** dentro de esa carpeta (no en una carpeta anidada).

### Modelos de la activación por voz (no están en el repositorio)

Se descargan una vez, con conexión a internet, y quedan dentro de `.venv`:

```
python -c "from openwakeword.utils import download_models; download_models()"
```

Sin este paso, la activación por voz muestra un error al encenderla; los comandos con F8 siguen funcionando.

Antes de distribuir Hey Cam a otras personas hay que revisar la licencia de estos modelos y del modelo de Vosk.

## Ejecutar

```
python main.py
```

## Pruebas

```
python -m unittest tests.test_timer_logic tests.test_command_processor tests.test_settings -v
```

## Cómo se usa la voz

### Con F8

Pulsa **F8** (en cualquier ventana) o el botón 🎤 y di un comando.

### Con la activación por voz

1. Pulsa el botón **👂 Activación por voz**. Se pone rojo mientras el micrófono está abierto.
2. Di la frase de activación. Por ahora es **«hey jarvis»**, un modelo ya entrenado que sirve como marcador de posición hasta tener uno propio para «Hey Cam».
3. Espera el pitido y di un comando.

La activación está apagada al abrir Hey Cam y no se recuerda entre sesiones, a propósito. El audio se analiza en memoria y no se guarda.

## Comandos de voz (en inglés)

Solo se ejecutan frases que coincidan exactamente con esta lista:

- `start the timer`, `pause the timer`, `resume the timer`, `reset the timer`
- `add one minute`, `subtract one minute`, `add thirty seconds`, `subtract thirty seconds`
- `set one minute`, `set two minutes`, `set three minutes`, `set five minutes`, `set ten minutes`

## Dónde se guarda la configuración

En `%APPDATA%\HeyCam\settings.json`, fuera de la carpeta del proyecto.