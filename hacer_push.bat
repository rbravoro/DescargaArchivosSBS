@echo off
chcp 65001 > nul
setlocal

set "GIT_EXE=C:\Users\rbravo\AppData\Local\Programs\Git\cmd\git.exe"
if not exist "%GIT_EXE%" (
    where git >nul 2>&1
    if %errorlevel% equ 0 (
        set "GIT_EXE=git"
    ) else (
        echo [ERROR] No se encontro git.exe.
        pause
        exit /b 1
    )
)

cd /d "%~dp0"

echo ======================================================================
echo   PUBLICACION EN GITHUB - rbravoro/DescargaArchivosSBS
echo ======================================================================
echo.
echo Ejecutando git push a GitHub...
echo (Si es la primera vez, se abrira una ventana en su navegador para autorizar).
echo.

"%GIT_EXE%" push -u origin main

set "EXIT_CODE=%errorlevel%"
echo.
if %EXIT_CODE% equ 0 (
    echo [EXITO] Codigo fuente publicado exitosamente en GitHub.
) else (
    echo [ERROR] Ocurrio un error al hacer push (Codigo: %EXIT_CODE%).
)
echo.
pause
exit /b %EXIT_CODE%
