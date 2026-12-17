@echo off
REM Zorin J.A.R.V.I.S. 4.1 - atalho para Windows (pre-visualizacao da interface)
REM Para usar todos os recursos de instalacao/personalizacao, execute no Zorin/Ubuntu:
REM   chmod +x iniciar_jarvis.sh && ./iniciar_jarvis.sh
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo Python nao encontrado no PATH. Instale o Python 3 com a opcao "tcl/tk and IDLE".
  pause
  exit /b 1
)

python -c "import tkinter" >nul 2>nul
if errorlevel 1 (
  echo Tkinter ausente. Reinstale o Python marcando "tcl/tk and IDLE".
  pause
  exit /b 1
)

echo Iniciando Zorin J.A.R.V.I.S. 4.1...
python -m app.main
if errorlevel 1 pause
