@echo off
rem Construye la version final y la comprime en el Escritorio
cd /d "%~dp0"

call build.bat
if errorlevel 1 exit /b 1

for /f %%i in ('powershell -nologo -command "Get-Date -Format yyyy-MM-dd-HHmm"') do set STAMP=%%i
set ZIP=%USERPROFILE%\Desktop\HeyCam-%STAMP%.zip

echo.
echo Comprimiendo en %ZIP% ...
tar -a -c -f "%ZIP%" -C dist HeyCam
if errorlevel 1 (
    echo ERROR: no se pudo crear el zip.
    exit /b 1
)

echo.
echo Listo: %ZIP%
dir "%ZIP%" | find "HeyCam"