@echo off
rem Construye Hey Cam como carpeta portatil en dist\HeyCam
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo ERROR: no se encontro el entorno virtual .venv
    exit /b 1
)

if not exist "models\vosk-model-small-en-us-0.15" (
    echo ERROR: falta el modelo de Vosk en models\vosk-model-small-en-us-0.15
    echo Consulta el README para descargarlo.
    exit /b 1
)

.venv\Scripts\python -m PyInstaller --noconfirm --clean --name HeyCam --collect-all vosk --collect-all openwakeword --add-data "models;models" main.py
if errorlevel 1 (
    echo.
    echo La construccion fallo. Revisa los mensajes de arriba.
    exit /b 1
)

echo.
echo Listo: dist\HeyCam\HeyCam.exe