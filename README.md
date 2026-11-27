# Hey Cam

**Your classroom. Your tools. One voice.**

Asistente de aula para Windows controlado por voz. Funciona sin internet y se usa junto a PowerPoint y otras herramientas de clase.

## Estado actual

- Dashboard flotante: mover, redimensionar, minimizar, siempre visible (📌) y elegir pantalla (🖥)
- Timer completo: presets, ajuste en minutos y segundos, duración personalizada y aviso al terminar (parpadeo y sonido opcional)
- Micrófono: selección por nombre y medidor de nivel
- Comandos de voz del timer con **F8**, que funciona desde cualquier ventana (también con PowerPoint en pantalla completa)
- Activación por voz opcional (apagada por defecto): di la frase, espera el pitido y di un comando
- **Modo compacto** (▭): solo se ven los números del timer, con un punto rojo si el micrófono está abierto
- Ayuda con la lista de comandos (❓)
- Registro de errores y aviso si Hey Cam no puede iniciar
- La configuración se recuerda entre sesiones

Todavía no hecho: marcador de equipos, biblioteca de vocabulario, agrupación inteligente, ícono propio y frase de activación propia («Hey Cam»).

## Usar la versión empaquetada

Para quien solo quiere usar Hey Cam, sin instalar Python:

1. Descarga el archivo `.zip`.
2. Clic derecho sobre el `.zip` → **Propiedades** → marca **Desbloquear** (si aparece) → Aceptar.
3. Extrae el contenido en una **carpeta nueva y vacía**, por ejemplo `C:\Users\tu-usuario\HeyCam`. No lo ejecutes desde dentro del zip y, al actualizar, no extraigas encima de una versión anterior.
4. Abre `HeyCam.exe`.

Lo que puede pasar:

- Windows muestra **«Windows protegió su PC»** porque el programa no está firmado. Pulsa **Más información → Ejecutar de todos modos**.
- La **primera apertura es lenta** (Windows analiza los archivos). Las siguientes son más rápidas.
- Si el micrófono no funciona, activa **Configuración → Privacidad y seguridad → Micrófono** y permite que las aplicaciones de escritorio lo usen.

La configuración vive fuera de la carpeta del programa, así que al actualizar no se pierde.

## Para desarrollo

### Requisitos

- Windows 11 de 64 bits
- Python 3.13 (versión con la que se ha probado)
- Un micrófono (se ha probado con un HyperX SoloCast)

### Instalación

```
git clone https://github.com/whatupcoz/hey-cam.git
cd hey-cam
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
```

Cada vez que abras una terminal nueva para trabajar en el proyecto, entra a la carpeta y activa el entorno con `.venv\Scripts\activate.bat`.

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

### Ejecutar

```
python main.py
```

### Pruebas

```
python -m unittest tests.test_timer_logic tests.test_command_processor tests.test_settings -v
```

### Construir el paquete

```
build.bat
```

Construye la versión final (sin ventana negra) en `dist\HeyCam`. Si algo falla y necesitas ver los errores en consola:

```
build.bat console
```

Para construir **y** comprimir en un `.zip` con fecha y hora en el Escritorio:

```
package.bat
```

Requiere el entorno `.venv` con PyInstaller instalado (`python -m pip install pyinstaller`) y los modelos de voz en la carpeta `models`. PyInstaller es solo una herramienta de construcción: no debe quedar en `requirements.txt`.

## Cómo se usa

### Botones de la barra superior

- **▭ / ⤢**: modo compacto (solo los números) y volver a la ventana completa
- **🖥**: elegir en qué pantalla aparece
- **❓**: lista de comandos de voz
- **📌**: mantener Hey Cam por encima de las demás ventanas
- **–** y **✕**: minimizar y cerrar

En modo compacto puedes mover la ventana arrastrando los números. El punto rojo indica que la activación por voz está encendida y el micrófono está abierto.

### Voz con F8

Pulsa **F8** (en cualquier ventana) o el botón 🎤 y di un comando.

### Voz con la activación por voz

1. Pulsa el botón **👂 Activación por voz**. Se pone rojo mientras el micrófono está abierto.
2. Di la frase de activación. Por ahora es **«hey jarvis»**, un modelo ya entrenado que sirve como marcador de posición hasta tener uno propio para «Hey Cam».
3. Espera el pitido y di un comando.

La activación está apagada al abrir Hey Cam y no se recuerda entre sesiones, a propósito. El audio se analiza en memoria y no se guarda.

## Comandos de voz (en inglés)

Solo se ejecutan frases que coincidan exactamente con esta lista:

**Timer**

- `start the timer`, `pause the timer`, `resume the timer`, `reset the timer`
- `add one minute`, `subtract one minute`, `add thirty seconds`, `subtract thirty seconds`
- `set one minute`, `set two minutes`, `set three minutes`, `set five minutes`, `set ten minutes`

**Ventana**

- `hide controls`: modo compacto (solo los números)
- `show controls`: vuelve a la ventana completa
- `hide timer`: minimiza la ventana; el timer sigue corriendo
- `show timer`: la restaura y la trae al frente

## Dónde se guardan los datos

En `%APPDATA%\HeyCam`, fuera de la carpeta del programa:

- `settings.json`: micrófono elegido, posición y tamaño de la ventana, siempre visible, sonido del timer y modo compacto
- `heycam.log`: registro de eventos y errores. Si algo falla, este es el archivo que hay que mirar. No contiene audio ni lo que se dice.

## Licencias

- Los modelos ya entrenados de openWakeWord tienen licencia **Creative Commons de uso no comercial** (CC BY-NC-SA 4.0). Está bien para uso gratuito entre colegas, pero hay que reemplazarlos por un modelo propio antes de cualquier uso comercial.
- El modelo de Vosk que se usa aparece como Apache 2.0 en copias de la página de modelos de Vosk; conviene confirmarlo en la fuente original antes de distribuir ampliamente.
- Revisar también las licencias de PySide6 y del resto de las dependencias antes de distribuir Hey Cam fuera del uso personal.