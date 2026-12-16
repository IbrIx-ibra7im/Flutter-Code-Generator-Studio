@echo off
REM Builds dist\FlutterCodeGeneratorStudio\FlutterCodeGeneratorStudio.exe (needs Python 3.10+)
python -m pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --windowed --name FlutterCodeGeneratorStudio --icon "assets\app_icon.ico" --add-data "templates;templates" --add-data "assets;assets" --add-data "tools;tools" main.py
echo.
echo Done: dist\FlutterCodeGeneratorStudio\FlutterCodeGeneratorStudio.exe
