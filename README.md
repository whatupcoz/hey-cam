# Hey Cam

**Your classroom. Your tools. One voice.**

Asistente de aula para Windows controlado por voz. Funciona sin internet y se usa junto a PowerPoint y otras herramientas de clase.

## Estado actual

- **Timer** con presets, ajuste en minutos y segundos, duración personalizada y aviso al terminar (parpadeo, sonido y, si estaba minimizado, la ventana reaparece sin quitarle el teclado a la presentación)
- **Seguimiento de tickets y Spanish freezes** por estudiante, con marcador grande para la clase, mensajes de celebración y copias de seguridad automáticas
- **Voz**: comandos con **F8** (desde cualquier ventana) o con una frase de activación opcional
- **Modo compacto** (▭): solo se ven los números del timer, con un punto rojo si el micrófono está abierto
- Dashboard flotante: mover, siempre visible (📌), elegir pantalla (🖥), ayuda con la lista de comandos (❓)
- Registro de errores y aviso si Hey Cam no puede iniciar
- La configuración y los datos se recuerdan entre sesiones

Todavía no hecho: canje de tickets por premios, renombrar estudiantes, exportar a CSV, biblioteca de vocabulario, agrupación inteligente, ícono propio y frase de activación propia («Hey Cam»).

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

Tus datos (configuración, estudiantes y copias de seguridad) viven fuera de la carpeta del programa, así que al actualizar no se pierden.

## Seguimiento de tickets y Spanish freezes

Cada estudiante tiene un **número** (el orden en que pegaste la lista), **tickets** y **Spanish freezes**. Ambos contadores suben o bajan de 1 a 10 por acción y **nunca bajan de cero**. Los totales se acumulan hasta que empieces un periodo nuevo.

### Primeros pasos

1. Pulsa **🎟** en la barra superior: aparece una franja flotante que muestra la última acción.
2. Pulsa **➕** y pega los nombres, uno por línea (por ejemplo, una columna copiada de Google Sheets o Excel). Los números siguen ese orden.
3. Pulsa **▾** para desplegar la lista y los controles manuales: número de estudiante, cantidad y los botones 🎟 + / − y ❄ + / −.
4. **↶ Deshacer** revierte la última acción, una por una y en orden.

### Marcador grande y mensajes

- **🏆** abre un marcador grande, centrado, para toda la clase: ordenado por tickets (🥇🥈🥉 para los tres primeros con tickets), con tickets y freezes de todos. El botón de arriba cambia entre orden por tickets y por número. Se actualiza solo y se puede arrastrar.
- Cada vez que se da o se quita algo aparece un **mensaje grande en el centro** unos segundos: dorado para tickets, azul para un freeze, verde si se quita un freeze, gris al quitar tickets o deshacer. No se puede hacer clic en él ni le quita el teclado a la presentación.

### Grupos, quitar estudiantes y periodos

- **＋ Grupo** crea otro grupo; el selector cambia entre ellos.
- **🗑 Quitar** saca a un estudiante de la lista. Su historial se conserva y su número no se reutiliza.
- **🔄 Nuevo periodo** (con confirmación) pone en cero los tickets y freezes del grupo activo. **Antes guarda una copia completa y, si la copia falla, no reinicia nada.** Deshacer no revierte un periodo nuevo: para volver atrás, restaura la copia (ver más abajo).

## Datos y privacidad

Todo se guarda **en el computador de cada profesor**, en `%APPDATA%\HeyCam`. Los nombres de los estudiantes **no están en el repositorio ni en el `.zip`**, y Hey Cam no envía datos por internet.

| Archivo | Contenido |
|---|---|
| `settings.json` | micrófono elegido, posición y tamaño de las ventanas, siempre visible, sonido, modo compacto |
| `tracker.db` | grupos, estudiantes, tickets, freezes e historial |
| `backups\` | copias de seguridad (ver abajo) |
| `heycam.log` | registro de eventos y errores; no contiene audio ni lo que se dice |

El audio del micrófono se analiza en memoria y no se guarda.

### Copias de seguridad

- **Automática:** al cerrar Hey Cam, si hubo cambios, guarda `tracker-auto-AAAAMMDD.db`: una copia por día de uso, y se conservan las 8 más recientes. No se hace al abrir, así que no suma tiempo de arranque.
- **De periodo:** `tracker-period-AAAAMMDD-HHMMSS.db`, al empezar un periodo nuevo. **Estas no se borran solas.**

### Restaurar una copia

1. Cierra Hey Cam.
2. En `%APPDATA%\HeyCam`, renombra el `tracker.db` actual (por ejemplo, a `tracker-viejo.db`).
3. Copia la copia elegida desde `backups` a `%APPDATA%\HeyCam` y renómbrala a `tracker.db`.
4. Abre Hey Cam.

No se borra nada en ningún paso: puedes deshacer el cambio renombrando de vuelta.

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
python -m unittest tests.test_timer_logic tests.test_command_processor tests.test_command_actions tests.test_command_router tests.test_settings tests.test_tracker_store tests.test_tracker_backup tests.test_ranking -v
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

## Cómo se usa la voz

### Con F8

Pulsa **F8** (en cualquier ventana) o el botón 🎤 y di un comando.

### Con la activación por voz

1. Pulsa el botón **👂 Activación por voz**. Se pone rojo mientras el micrófono está abierto (en modo compacto, un punto rojo lo indica).
2. Di la frase de activación. Por ahora es **«hey jarvis»**, un modelo ya entrenado que sirve como marcador de posición hasta tener uno propio para «Hey Cam».
3. Espera el pitido y di un comando.

La activación está apagada al abrir Hey Cam y no se recuerda entre sesiones, a propósito. El interruptor 🔔 / 🔕 del timer silencia **todos** los sonidos de Hey Cam.

### Botones de la barra superior

**▭ / ⤢** modo compacto · **🎟** seguimiento · **🖥** elegir pantalla · **❓** lista de comandos · **📌** siempre visible · **–** y **✕** minimizar y cerrar. En modo compacto puedes mover la ventana arrastrando los números.

## Comandos de voz (en inglés)

Solo se ejecutan frases que coincidan exactamente con esta lista. El botón **❓** muestra la lista al día.

**Timer**

- `start the timer`, `pause the timer`, `resume the timer`, `reset the timer` (también las versiones cortas: `start timer`, `pause timer`, `resume timer`, `reset timer`)
- `start a one / two / three / five / ten minute timer`
- `add one minute`, `add two minutes`, `add five minutes`, `add thirty seconds`
- `subtract one minute`, `subtract thirty seconds`
- `set one / two / three / five / ten / fifteen / twenty minutes`

**Ventana**

- `hide controls`: modo compacto · `show controls`: vuelve a la ventana completa
- `hide timer`: minimiza la ventana (el timer sigue corriendo) · `show timer`: la restaura

**Seguimiento**

- `show tracker` · `hide tracker`
- `display leaderboard` (o `leaderboard on`) · `hide leaderboard` (o `leaderboard off`)

Con el seguimiento **abierto**, además (solo existen para los estudiantes del grupo activo, números del 1 al 20):

- `give three tickets to number seven` (de 1 a 10 tickets)
- `freeze number seven` · `unfreeze number seven`
- `undo`

## Licencias

- Los modelos ya entrenados de openWakeWord tienen licencia **Creative Commons de uso no comercial** (CC BY-NC-SA 4.0). Está bien para uso gratuito entre colegas, pero hay que reemplazarlos por un modelo propio antes de cualquier uso comercial.
- El modelo de Vosk que se usa aparece como Apache 2.0 en copias de la página de modelos de Vosk; conviene confirmarlo en la fuente original antes de distribuir ampliamente.
- Revisar también las licencias de PySide6 y del resto de las dependencias antes de distribuir Hey Cam fuera del uso personal.