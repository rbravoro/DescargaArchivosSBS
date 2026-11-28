@echo off
chcp 65001 > nul
setlocal enabledelayedexpansion

echo ======================================================================
echo   DASHBOARD DEL SISTEMA FINANCIERO PERUANO (SBS)
echo   Créditos Directos y Depósitos por Oficinas
echo   Caja Rural de Ahorro y Crédito Los Andes
echo ======================================================================
echo.

set "SCRIPT_DIR=%~dp0"
cd /d "%SCRIPT_DIR%"

:: Buscar intérprete de Python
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
        pause
        exit /b 1
    )
)

echo [INFO] Usando Python: %PYTHON_EXE%
echo [INFO] Iniciando servidor de Streamlit...
echo [INFO] La aplicación web se abrirá automáticamente en su navegador.
echo [INFO] Para detener el servidor, presione Ctrl+C en esta ventana.
echo.

"%PYTHON_EXE%" -m streamlit run app.py --server.port=8501 --server.headless=false --browser.serverAddress="localhost"

if %errorlevel% neq 0 (
    echo.
    echo [AVISO] El servidor se ha detenido.
    pause
)
