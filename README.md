# Hey Cam

**Your classroom. Your tools. One voice.**

Asistente de aula para Windows controlado por voz. Funciona sin internet y se usa junto a PowerPoint y otras herramientas de clase.

## Estado actual

- Dashboard flotante (mover, redimensionar, minimizar, siempre visible, elegir pantalla)
- Timer completo con presets, ajuste en segundos y aviso al terminar
- Micrófono: selección por nombre y medidor de nivel
- Comandos de voz del timer con F8 (funciona desde cualquier ventana)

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

### Modelo de voz (no está en el repositorio)

1. Descarga `vosk-model-small-en-us-0.15` desde https://alphacephei.com/vosk/models
2. Extrae el contenido para que quede en `models\vosk-model-small-en-us-0.15`
3. Comprueba que `am`, `conf`, `graph` e `ivector` estén **directamente** dentro de esa carpeta (no en una carpeta anidada).

## Ejecutar

```
python main.py
```

## Pruebas

```
python -m unittest tests.test_timer_logic tests.test_command_processor -v
```

## Comandos de voz (en inglés)

Pulsa **F8** (o el botón 🎤) y di una de estas frases exactas:

- `start the timer`, `pause the timer`, `resume the timer`, `reset the timer`
- `add one minute`, `subtract one minute`, `add thirty seconds`, `subtract thirty seconds`
- `set one minute`, `set two minutes`, `set three minutes`, `set five minutes`, `set ten minutes`

Solo se ejecutan frases que coincidan exactamente con esta lista.