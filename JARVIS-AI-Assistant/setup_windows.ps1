# One-click setup for Windows (PowerShell). Run from the project folder:
#   powershell -ExecutionPolicy Bypass -File setup_windows.ps1
$ErrorActionPreference = "Stop"
py -3.11 -m venv venv
.\venv\Scripts\python.exe -m pip install --upgrade pip
.\venv\Scripts\python.exe -m pip install -r requirements.txt

$model = "vosk-model-small-en-us-0.15"
if (-not (Test-Path "models\$model")) {
    Write-Host "Downloading speech model (about 40 MB)..."
    New-Item -ItemType Directory -Force models | Out-Null
    Invoke-WebRequest "https://alphacephei.com/vosk/models/$model.zip" -OutFile "models\vosk.zip"
    Expand-Archive "models\vosk.zip" -DestinationPath "models" -Force
    Remove-Item "models\vosk.zip"
}
Write-Host "Now install Ollama from https://ollama.com/download, then run:  ollama pull llama3.2:1b"
Write-Host "Start JARVIS with:  .\venv\Scripts\python.exe main.py"
