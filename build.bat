python -m PyInstaller --onefile --hidden-import "pywin32" --collect-all ttkbootstrap_icons_bs --collect-all vosk --collect-all chlorophyll --windowed --icon=icon.ico --name StreamerConsole run.py
rmdir /s /q dist\config
xcopy /s /y config\ dist\config\
rmdir /s /q dist\templates
xcopy /s /y templates\ dist\templates\