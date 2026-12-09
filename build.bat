@echo off
rem Construye Hey Cam como carpeta portatil en dist\HeyCam
rem   build.bat           -> version final, sin ventana negra
rem   build.bat console   -> version de diagnostico, con la consola visible
cd /d "%~dp0"

set MODE=--windowed
if /I "%1"=="console" set MODE=

if not exist ".venv\Scripts\python.exe" (
    echo ERROR: no se encontro el entorno virtual .venv
    exit /b 1
)

if not exist "models\vosk-model-small-en-us-0.15" (
    echo ERROR: falta el modelo de Vosk en models\vosk-model-small-en-us-0.15
    echo Consulta el README para descargarlo.
    exit /b 1
)

if not exist "assets\heycam_icon.ico" (
    echo ERROR: falta assets\heycam_icon.ico
    exit /b 1
)

.venv\Scripts\python -m PyInstaller --noconfirm --clean --name HeyCam --icon "assets\heycam_icon.ico" %MODE% --collect-all vosk --collect-all openwakeword --add-data "models;models" --add-data "assets;assets" main.py
if errorlevel 1 (
    echo.
    echo La construccion fallo. Revisa los mensajes de arriba.
    exit /b 1
)

echo.
if "%MODE%"=="" (
    echo Listo: dist\HeyCam\HeyCam.exe  [version con consola]
) else (
    echo Listo: dist\HeyCam\HeyCam.exe  [version final, sin consola]
)