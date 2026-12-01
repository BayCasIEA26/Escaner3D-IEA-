@echo off
title Control Escaner 3D - Iniciando...
cd /d "%~dp0"

if not exist "venv\Scripts\activate.bat" (
    echo [ERROR] No se encontro el entorno virtual en "venv\Scripts\activate.bat".
    echo Crea primero el entorno virtual con: python -m venv venv
    pause
    exit /b 1
)

call "venv\Scripts\activate.bat"
echo Entorno virtual activado. Iniciando interfaz grafica...
python main.py

if errorlevel 1 (
    echo.
    echo [AVISO] El programa finalizo con un codigo de error (%errorlevel%).
    pause
)