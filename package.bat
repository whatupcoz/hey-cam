@echo off
rem Construye la version final y la comprime en el Escritorio
cd /d "%~dp0"

call build.bat
if errorlevel 1 exit /b 1

rem La fecha se saca con Python, que es mas rapido y fiable que PowerShell
for /f "usebackq delims=" %%i in (`.venv\Scripts\python -c "print(str(__import__('datetime').datetime.now())[:16].replace(' ','-').replace(':',''))"`) do set STAMP=%%i
if not defined STAMP set STAMP=manual
set ZIP=%USERPROFILE%\Desktop\HeyCam-%STAMP%.zip

echo.
echo Comprimiendo en %ZIP% ...
echo (puede tardar de 1 a 3 minutos sin mostrar nada)
tar -a -c -f "%ZIP%" -C dist HeyCam
if errorlevel 1 (
    echo ERROR: no se pudo crear el zip.
    exit /b 1
)

echo.
echo Listo: %ZIP%
dir "%ZIP%" | find "HeyCam"