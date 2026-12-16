# Hey Cam

**Your classroom. Your tools. One voice.**

Asistente de aula para Windows controlado por voz. Funciona sin internet y se usa junto a PowerPoint y otras herramientas de clase.

## Estado actual

- **Timer** con presets, ajuste en minutos y segundos, duración personalizada y aviso al terminar (parpadeo, sonido y, si estaba oculto, vuelve a aparecer sin quitarle el teclado a la presentación)
- **Seguimiento de tickets y Spanish freezes** por estudiante, con marcador grande para la clase, mensajes de celebración y copias de seguridad automáticas
- **Grupos inteligentes**: arma grupos con reglas por nivel, evita repetir parejas, permite ajustar a mano y los presenta a la clase con una animación; también por voz
- **Voz**: comandos con **F8** (desde cualquier ventana) o con una frase de activación opcional
- **Pantalla limpia para los estudiantes**: solo una insignia «Hey Cam» con el estado de la voz (Listening / Not listening). El timer aparece en su lugar solo cuando hay un tiempo puesto o corriendo, y la insignia vuelve cuando termina
- **Panel del profesor**: se abre con un clic en la insignia, con barra lateral desplegable (Timer, Class Flow, Leaderboard, Smart Grouping, Vocabulary Flow, Display Settings, Settings, Help, Minimize y Exit)
- **Class Flow**: el cronograma de la clase por etapas, con un reloj maestro que nunca se reinicia, ajuste automático del tiempo y pausa. Se controla desde el panel y los estudiantes no lo ven, salvo que decidas mostrarlo
- **Display Settings**: eliges qué ven los estudiantes (timer, Vocabulary Flow y Class Flow; la insignia siempre se ve). Ocultar algo no lo detiene: solo deja de proyectarse
- **Pantalla del aula**: lo que ven los estudiantes aparece en la pantalla que elijas, y lo privado del profesor en la otra
- Registro de errores y aviso si Hey Cam no puede iniciar
- La configuración y los datos se recuerdan entre sesiones

**Idioma:** todo lo que ven los estudiantes en la pantalla del aula está en inglés (marcador, mensajes, equipos, grupos). Los paneles y cuadros que solo ve el profesor están en español.

Todavía no hecho: canje de tickets por premios, exportar a CSV, renombrar un grupo, biblioteca de vocabulario, ícono propio, frase de activación propia («Hey Cam») y otros estilos de animación.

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

Tus datos (configuración, estudiantes, niveles y copias de seguridad) viven fuera de la carpeta del programa, así que al actualizar no se pierden.

## Pantalla del aula

Con una pantalla extendida (por ejemplo, un televisor o proyector), Hey Cam separa lo que ven los estudiantes de lo que ves tú:

- **Pantalla del aula**: el mensaje grande de tickets, el marcador, la franja del seguimiento y los grupos.
- **Tu pantalla**: el panel privado de grupos (con los niveles).

Para elegirla, abre el panel del profesor → **Settings** → **Elegir pantalla del aula…** y marca la pantalla que ven los estudiantes. Hey Cam recuerda la elección; si esa pantalla se desconecta, usa la principal.

Si solo hay una pantalla, el panel privado muestra un aviso: los estudiantes podrían ver los niveles, así que úsalo antes de clase.

## Seguimiento de tickets y Spanish freezes

Cada estudiante tiene un **número** (el orden en que pegaste la lista), **tickets** y **Spanish freezes**. Ambos contadores suben o bajan de 1 a 10 por acción y **nunca bajan de cero**. Los totales se acumulan hasta que empieces un periodo nuevo.

### Primeros pasos

1. Abre el panel del profesor y pulsa **Leaderboard**: aparece una franja flotante que muestra la última acción.
2. Pulsa **➕** y pega los nombres, uno por línea (por ejemplo, una columna copiada de Google Sheets o Excel). Los números siguen ese orden.
3. Pulsa **▾** para desplegar la lista y los controles manuales: número de estudiante, cantidad y los botones 🎟 + / − y ❄ + / −.
4. **↶ Deshacer** revierte la última acción, una por una y en orden.

### Marcador grande y mensajes

- **🏆** abre un marcador grande, centrado, para toda la clase: ordenado por tickets (🥇🥈🥉 para los tres primeros con tickets), con tickets y freezes de todos. El botón de arriba cambia entre orden por tickets y por número. Se actualiza solo y se puede arrastrar.
- Cada vez que se da o se quita algo aparece un **mensaje grande en el centro** unos segundos: dorado para tickets, azul para un freeze, verde si se quita un freeze, gris al quitar tickets o deshacer. No se puede hacer clic en él ni le quita el teclado a la presentación.

### Grupos, quitar estudiantes y periodos

- **＋ Grupo** crea otro grupo de estudiantes; el selector cambia entre ellos.
- **✏ Renombrar** cambia el nombre del estudiante elegido (su número e historial no cambian).
- **🗑 Quitar** saca a un estudiante de la lista. Su historial se conserva y su número no se reutiliza.
- **🔄 Nuevo periodo** (con confirmación) pone en cero los tickets y freezes del grupo activo. **Antes guarda una copia completa y, si la copia falla, no reinicia nada.** Deshacer no revierte un periodo nuevo: para volver atrás, restaura la copia (ver más abajo). También empieza un historial nuevo de parejas para los grupos inteligentes.

## Grupos inteligentes

Arma grupos de trabajo para la clase con reglas por nivel de cada estudiante, sin repetir parejas, y los presenta en la pantalla del aula.

### El panel privado

Pulsa **Smart Grouping** en el panel del profesor. El panel se abre en **tu pantalla** (la que no es la del aula) y tiene:

- **Presente** de cada estudiante: se guarda por día. Los ausentes no entran en los grupos. **Todos presentes** limpia las ausencias del día.
- **Nivel** de cada estudiante: Alto, Medio, Bajo o Sin clasificar. Solo lo ves tú: los niveles nunca aparecen en el marcador, en los mensajes ni en la ventana de grupos.
- Un resumen: presentes y cuántos hay de cada nivel.
- **Tamaño del grupo** y los botones **Crear grupos**, **Mezclar de nuevo**, **Confirmar** y **Ocultar grupos**, además de la casilla **Animación**.

### Las reglas

- Como máximo **un estudiante de nivel bajo por grupo**.
- Todo grupo con uno de nivel bajo tiene **uno de nivel alto**.
- Los grupos son parejos en tamaño (se diferencian como máximo en uno). Con 17 estudiantes en grupos de 3, salen cinco de 3 y uno de 2.
- **Evita repetir parejas**: mira los repartos que confirmaste en el periodo actual, y los más recientes pesan más. El resultado tiene azar entre las mejores opciones.
- **Si las reglas no se pueden cumplir**, no rompe nada: te explica por qué (con cantidades, nunca nombres) y te deja elegir **Usar N grupos** o **Ignorar los niveles esta vez**.

### Crear, mezclar, ajustar y confirmar

- **Crear grupos** y **Mezclar de nuevo** presentan los grupos a la clase con una animación de unos 14 segundos como máximo: cada equipo aparece al centro, sus nombres entran uno por uno y la caja se desliza a su lugar. Un clic sobre la ventana de la clase salta la animación. La casilla **Animación** la apaga.
- **Mover** pasa a un estudiante a otro equipo; **Intercambiar** cambia a dos estudiantes de equipo. Los cambios se ven al instante en la pantalla del aula y no repiten la animación. Si un cambio rompe una regla, el aviso aparece solo en tu panel.
- **Confirmar** guarda el reparto en el historial. Después de confirmar no se puede editar: crea o mezcla de nuevo.
- Los equipos se llaman **Team Blue, Green, Orange, Purple, Red, Yellow, Turquoise, Pink y Gray**.

### Por voz

Los comandos de grupos solo existen **con el seguimiento abierto** (Leaderboard), y se dicen después de la frase de activación o de F8. Si no se pueden crear los grupos, el panel privado se abre en tu pantalla para que decidas.

## Datos y privacidad

Todo se guarda **en el computador de cada profesor**, en `%APPDATA%\HeyCam`. Los nombres de los estudiantes y sus niveles **no están en el repositorio ni en el `.zip`**, y Hey Cam no envía datos por internet.

| Archivo | Contenido |
|---|---|
| `settings.json` | micrófono elegido, sonido, pantalla del aula, qué ven los estudiantes (Display Settings) y la posición de las ventanas del seguimiento y del vocabulario |
| `tracker.db` | grupos, estudiantes, tickets, freezes, historial, **niveles**, asistencia, repartos confirmados y manos levantadas (Hands Up) |
| `backups\` | copias de seguridad (ver abajo) |
| `heycam.log` | registro de eventos y errores; no contiene audio ni lo que se dice |

El audio del micrófono se analiza en memoria y no se guarda.

**Cámara (Hands Up, opcional).** La cámara está **apagada** cada vez que se abre Hey Cam y solo se enciende cuando el profesor lo pide (interruptor en la página Hands Up o por voz). Mientras está encendida, los estudiantes ven el aviso "Camera on" en la pantalla del aula. Cada imagen se analiza en memoria solo para ver qué tarjetas numeradas hay a la vista y se descarta al instante: **no se guarda ninguna foto ni video y nada se envía por internet**. Lo único que se registra es el número del estudiante que levantó la tarjeta y la hora. Si Hands Up está oculto en Display Settings, la cámara no se puede encender.

**Los niveles son información privada.** Están dentro de `tracker.db` y de **todas las copias de seguridad**, así que trata esos archivos como privados: no los compartas ni los subas a ningún sitio.

### Copias de seguridad

- **Automática:** al cerrar Hey Cam, si hubo cambios, guarda `tracker-auto-AAAAMMDD.db`: una copia por día de uso, y se conservan las 8 más recientes. No se hace al abrir, así que no suma tiempo de arranque.
- **De periodo:** `tracker-period-AAAAMMDD-HHMMSS.db`, al empezar un periodo nuevo. **Estas no se borran solas.**

### Restaurar una copia

1. Cierra Hey Cam.
2. En `%APPDATA%\HeyCam`, renombra el `tracker.db` actual (por ejemplo, a `tracker-viejo.db`).
3. Copia la copia elegida desde `backups` a `%APPDATA%\HeyCam` y renómbrala a `tracker.db`.
4. Abre Hey Cam.

No se borra nada en ningún paso: puedes deshacer el cambio renombrando de vuelta.

El archivo de datos se actualiza solo a la versión nueva la primera vez que se abre; **una versión vieja de Hey Cam no podrá abrir un `tracker.db` ya actualizado**.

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
python -c "import unittest,glob,os; n=['tests.'+os.path.basename(f)[:-3] for f in glob.glob('tests/test_*.py')]; unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromNames(n))"
```

La animación y las ventanas no tienen pruebas automáticas: se comprueban a ojo. Lo que sí está probado es la lógica: reglas de los grupos, el cronograma de la animación, los datos y los comandos.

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

1. En el panel del profesor → **Settings**, pulsa el botón **👂 Activación por voz**. La insignia muestra **Listening** mientras el micrófono está abierto.
2. Di la frase de activación. Por ahora es **«hey jarvis»**, un modelo ya entrenado que sirve como marcador de posición hasta tener uno propio para «Hey Cam».
3. Espera el pitido y di un comando.

La activación está apagada al abrir Hey Cam y no se recuerda entre sesiones, a propósito. El interruptor 🔔 / 🔕 del timer silencia **todos** los sonidos de Hey Cam.

### El panel del profesor

Haz clic en la insignia «Hey Cam» (o di `show controls`) para abrirlo. Barra lateral: **Timer**, **Class Flow**, **Leaderboard** (seguimiento), **Smart Grouping**, **Vocabulary Flow** y **Display Settings**; abajo, **Settings** (voz, micrófono y pantalla del aula), **Help** (lista de comandos), **Minimize** y **Exit**. Cerrar el panel no cierra Hey Cam: para salir, usa **Exit**. La insignia se puede arrastrar.

## Comandos de voz (en inglés)

Solo se ejecutan frases que coincidan exactamente con esta lista. El botón **❓** muestra la lista al día.

**Timer**

- `start the timer`, `pause the timer`, `resume the timer`, `reset the timer` (también las versiones cortas: `start timer`, `pause timer`, `resume timer`, `reset timer`)
- `start a one / two / three / five / ten minute timer`
- `add one minute`, `add two minutes`, `add five minutes`, `add thirty seconds`
- `subtract one minute`, `subtract thirty seconds`
- `set one / two / three / five / ten / fifteen / twenty minutes`

**Ventana**

- `hide controls`: oculta el panel del profesor · `show controls`: lo muestra
- `hide timer`: oculta la insignia y el timer de la pantalla (el timer sigue corriendo) · `show timer`: los vuelve a mostrar

**Seguimiento**

- `show tracker` · `hide tracker`
- `display leaderboard` (o `leaderboard on`) · `hide leaderboard` (o `leaderboard off`)

**Con el seguimiento abierto**, además (solo existen para los estudiantes del grupo activo, números del 1 al 20):

- `give three tickets to number seven` (de 1 a 10 tickets)
- `freeze number seven` · `unfreeze number seven`
- `undo`

**Grupos** (también solo con el seguimiento abierto):

- `create groups of two / three / four / five / six` · `make pairs`
- `reshuffle the groups` · `confirm the groups`
- `display groups` (o `show me the groups again`): muestra los grupos completos, sin repetir la animación
- `show me yellow team` o `display yellow team`: muestra un solo equipo. Colores: blue, green, orange, purple, red, yellow, turquoise, pink, gray
- `hide groups`

**Class Flow**

- `start class`: abre la preparación de la clase
- Con la clase en marcha: `pause class`, `resume class` e `i'm in <etapa>` (el nombre de la etapa tal como está en el plan)

## Licencias

- Los modelos ya entrenados de openWakeWord tienen licencia **Creative Commons de uso no comercial** (CC BY-NC-SA 4.0). Está bien para uso gratuito entre colegas, pero hay que reemplazarlos por un modelo propio antes de cualquier uso comercial.
- El modelo de Vosk que se usa aparece como Apache 2.0 en copias de la página de modelos de Vosk; conviene confirmarlo en la fuente original antes de distribuir ampliamente.
- Revisar también las licencias de PySide6 y del resto de las dependencias antes de distribuir Hey Cam fuera del uso personal.

## Vocabulario

Muestra el vocabulario de la clase con imagen, definición y ejemplo, y guarda cada palabra en una biblioteca local para reutilizarla.

- **Tarjeta grande y widget pequeño:** la palabra se abre al centro de la pantalla del aula y luego pasa a un widget pequeño en la parte superior, que rota las palabras de la clase. Se puede arrastrar y recuerda su posición. Las definiciones se pueden ocultar (modo compacto).
- **Panel privado (Vocabulary Flow):** se abre en la pantalla del profesor. Permite pedir una palabra, controlar la clase de hoy, ver la biblioteca, pegar la lista de palabras de la clase y guardar las claves.
- **Palabras nuevas automáticas:** si la palabra no está en la biblioteca, Hey Cam busca la imagen en Pixabay y pide una definición sencilla y un ejemplo a Gemini, sin tocar la pantalla del aula hasta que todo esté listo. Unos 11 segundos después se guarda sola en la biblioteca (solo si tiene imagen y definición).
- **Biblioteca local:** las palabras guardadas se muestran al instante y sin internet. Se guardan en `%APPDATA%\HeyCam\vocabulary` (base de datos e imágenes), con el autor, el identificador, la licencia y el enlace de cada imagen.

### Comandos de voz

- **Pedir una palabra:** `what's the meaning of harbor`, `what is the meaning of harbor`, `what does harbor mean`, `define harbor`.
- **Control:** `next word`, `previous word`, `pause vocabulary`, `resume vocabulary`, `hide definitions`, `show definitions`, `repeat the example`.
- **Corregir:** `change image` (siguiente imagen de la palabra; también funciona con palabras guardadas) y `remove word` (quita la palabra de la clase; si Hey Cam la guardó en esta clase, también la borra de la biblioteca; las palabras guardadas de antes nunca se borran por voz).

Las frases de vocabulario solo existen si hay palabras en la biblioteca o en la lista de la clase. La lista de la clase se pega en el panel (una palabra por línea) antes de empezar; el panel avisa qué palabras el modelo de voz no conoce, porque esas no se pueden decir.

**Palabras fuera de la lista:** también se pueden pedir, solo con la frase completa `what's the meaning of …` (o `what is the meaning of …`). Se entienden algo peor que las de la lista y, si suenan parecidas a una palabra de la lista, pueden confundirse (por ejemplo `ladder` con `lantern`). La línea de estado de la página Settings del panel muestra lo que se entendió; si la tarjeta es incorrecta, `remove word`.

### Claves y privacidad

- **Pixabay** (imágenes, gratis) y **Gemini** (definiciones, capa gratuita de Google AI Studio). Cada una se pega una sola vez en el panel y se guarda en un archivo de este computador (`pixabay_key.txt`, `gemini_key.txt` en `%APPDATA%\HeyCam`) o se toma de las variables de entorno `PIXABAY_API_KEY` y `GEMINI_API_KEY`. **Nunca van en el repositorio.**
- A Gemini solo se le envía la palabra (y su sentido, si se escribió). En la capa gratuita, Google puede usar lo que se envía para mejorar sus productos; no se envía nada de los estudiantes.
- Las imágenes vienen de Pixabay: el selector muestra su crédito y las búsquedas se guardan 24 horas para no repetir peticiones.
- La capa gratuita de Gemini tiene límites de uso (en la cuenta del autor: 15 solicitudes por minuto y 500 por día para el modelo usado); pueden cambiar.
- Las palabras nuevas necesitan internet; las de la biblioteca no.