# JARVIS - AI Voice Assistant (Python)

A privacy-friendly desktop voice assistant with **user accounts and personalisation**.
Offline speech recognition (Vosk), offline text-to-speech (pyttsx3), a local LLM (Ollama),
desktop automation, reminders, PDF Q&A and a futuristic CustomTkinter dashboard.

## Features
- Sign up / sign in (salted PBKDF2 hashing, login lockout). Every user has separate chats, reminders, PDFs.
- Personalisation: your name, assistant name, personality, voice speed, interests, custom shortcuts, model.
- Voice + text chat with streaming AI replies and conversation memory.
- Safe automation: only whitelisted apps/sites open; AI output is never executed.
- Voice reminders ("remind me to call mom at five thirty p m") with due notifications.
- PDF assistant: upload, ask questions, summarize, explain in simple English.
- 100% local and free. No cloud accounts, no API keys.

## Setup (Windows 11, Python 3.11)
1. Install Python 3.11 (tick "Add to PATH"), and Ollama from https://ollama.com/download
2. `powershell -ExecutionPolicy Bypass -File setup_windows.ps1`
3. `ollama pull llama3.2:1b`
4. `.\venv\Scripts\python.exe main.py --check`   (health check)
5. `.\venv\Scripts\python.exe main.py`            (start JARVIS) or double-click `run_jarvis.bat`

## Tests
`python -m pytest -v`

## Build a Windows .exe
```
.\venv\Scripts\activate
build_exe.bat
```
Result: `dist\JARVIS\JARVIS.exe` (keep the `models` folder beside it). User data is stored in `%APPDATA%\JARVIS`.
Optional installer: install Inno Setup, open `installer.iss`, press Compile -> `JARVIS-Setup.exe`.

## Voice examples
"Open YouTube" - "Search for python tutorials" - "What time is it" - "Remind me to drink water in 20 minutes"
- "Show my reminders" - or ask anything.

## Architecture
```
GUI (CustomTkinter) -> Dashboard/ChatPage -> background threads -> queue -> GUI
   Login -> AuthService -> SQLite
   Chat  -> CommandHandler (safe whitelist) -> else OllamaBrain (local LLM)
   Mic   -> Vosk STT        Reply -> pyttsx3 TTS (own thread)
   PDF   -> PyMuPDF -> keyword retrieval -> OllamaBrain
```
