@echo off
rem TocaAR - inicia o app Python (webcam + MediaPipe).
rem Uso: TocaAR.bat            (camera 0)
rem      TocaAR.bat --camera 1 (outra camera)
rem      TocaAR.bat --no-camera (so teclado)
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Primeira execucao: criando ambiente virtual e instalando dependencias...
    python -m venv .venv || goto :erro
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :erro
)

".venv\Scripts\python.exe" main.py %*
if errorlevel 1 goto :erro
exit /b 0

:erro
echo.
echo O TocaAR terminou com erro. Veja a mensagem acima.
pause
exit /b 1
