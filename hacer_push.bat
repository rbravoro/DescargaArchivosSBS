@echo off
chcp 65001 > nul
setlocal

set "PATH=C:\Users\rbravo\AppData\Local\Programs\Git\cmd;C:\Users\rbravo\AppData\Local\Programs\Git\ucrt64\bin;C:\Users\rbravo\AppData\Local\Programs\Git\bin;%PATH%"

cd /d "%~dp0"

echo ======================================================================
echo   PUBLICACION EN GITHUB - rbravoro/DescargaArchivosSBS
echo ======================================================================
echo.
echo Ejecutando git push a GitHub...
echo (Si es la primera vez, se abrira una ventana en su navegador para autorizar).
echo.

git.exe push -u origin main

set "EXIT_CODE=%errorlevel%"
echo.
if %EXIT_CODE% equ 0 (
    echo [EXITO] ¡Codigo fuente publicado exitosamente en GitHub!
) else (
    echo [ERROR] Ocurrio un error al hacer push (Codigo: %EXIT_CODE%).
)
echo.
pause
exit /b %EXIT_CODE%
