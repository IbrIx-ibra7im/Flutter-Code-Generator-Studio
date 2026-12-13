@echo off
REM Builds dist\FlutterCodeGeneratorStudio\FlutterCodeGeneratorStudio.exe (needs Python 3.10+)
python -m pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --windowed --name FlutterCodeGeneratorStudio --add-data "templates;templates" main.py
echo.
echo Done: dist\FlutterCodeGeneratorStudio\FlutterCodeGeneratorStudio.exe
