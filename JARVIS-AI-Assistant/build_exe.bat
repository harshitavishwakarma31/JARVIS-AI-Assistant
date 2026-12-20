@echo off
REM Builds dist\JARVIS\JARVIS.exe  (run inside the activated venv)
cd /d "%~dp0"
".\venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --windowed --name JARVIS --collect-all customtkinter --collect-all vosk --collect-all _sounddevice_data --hidden-import pyttsx3.drivers --hidden-import pyttsx3.drivers.sapi5 main.py
if not exist dist\JARVIS\models mkdir dist\JARVIS\models
xcopy /E /I /Y models dist\JARVIS\models
echo.
echo Done. Run dist\JARVIS\JARVIS.exe   (Ollama must be installed on the PC)
