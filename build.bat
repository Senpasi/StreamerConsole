@echo off
setlocal enabledelayedexpansion

echo Инкремент версии...
py version_manager.py

python -m PyInstaller --onefile --version-file version_info.txt --hidden-import "pywin32" --collect-all ttkbootstrap_icons_bs --collect-all vosk --collect-all chlorophyll --add-data "locale;locale" --windowed --icon=icon.ico --name StreamerConsole run.py

REM Копируем конфиг
if exist config (
    rmdir /s /q dist\config
    xcopy /s /y config\* dist\config\
)

REM Копируем шаблоны
if exist templates (
    rmdir /s /q dist\templates
    xcopy /s /y templates\* dist\templates\
)