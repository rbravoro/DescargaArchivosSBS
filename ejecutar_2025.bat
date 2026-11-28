@echo off
chcp 65001 > nul
setlocal enabledelayedexpansion

echo ======================================================================
echo   PROCESO COMPLEMENTARIO SBS 2025: CREDITOS Y DEPOSITOS POR OFICINAS
echo   Descarga, Consolidacion y Cuadre Integral - Caja Los Andes
echo ======================================================================
echo.

set "SCRIPT_DIR=%~dp0"
cd /d "%SCRIPT_DIR%"

:: Filtrar argumentos para detectar modo silencioso
set "IS_SILENT=0"
set "PYTHON_ARGS="

for %%A in (%*) do (
    if /i "%%~A"=="/silent" (
        set "IS_SILENT=1"
    ) else if /i "%%~A"=="--silent" (
        set "IS_SILENT=1"
    ) else if /i "%%~A"=="/nopause" (
        set "IS_SILENT=1"
    ) else (
        set "PYTHON_ARGS=!PYTHON_ARGS! %%A"
    )
)

:: Buscar ejecutable de Python
set "PYTHON_EXE=C:\Users\rbravo\AppData\Local\Programs\Python\Python311\python.exe"

if not exist "%PYTHON_EXE%" (
    where python >nul 2>&1
    if %errorlevel% equ 0 (
        set "PYTHON_EXE=python"
    ) else (
        echo [ERROR] No se encontro el interprete de Python en:
        echo   %PYTHON_EXE%
        echo Por favor instale Python 3.11 o agreguelo al PATH.
        echo.
        if "%IS_SILENT%"=="0" pause
        exit /b 1
    )
)

echo Usando Python: %PYTHON_EXE%
echo Ejecutando proceso complementario 2025 y cuadres...
echo.

"%PYTHON_EXE%" proceso_2025.py !PYTHON_ARGS!

set "EXIT_CODE=%errorlevel%"
echo.
if %EXIT_CODE% equ 0 (
    echo [EXITO] Proceso complementario 2025 finalizado y auditado exitosamente.
) else (
    echo [ERROR] Ocurrio un error en la ejecucion. Codigo de salida: %EXIT_CODE%
)

:: Si no esta en modo silencioso, pausar para que el usuario pueda ver la pantalla
if "%IS_SILENT%"=="0" pause

exit /b %EXIT_CODE%
