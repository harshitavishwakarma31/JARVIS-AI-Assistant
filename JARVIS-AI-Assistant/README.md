# JARVIS – AI Voice Assistant 🤖

A privacy-focused AI desktop voice assistant built with Python. JARVIS combines voice recognition, local AI conversations, desktop automation, reminders, PDF assistance, and user personalisation in a futuristic desktop interface.

Designed to run locally on Windows using Ollama, Vosk, and Python.

## ✨ Features

- **User Authentication:** Sign up and sign in with password hashing and login lockout.
- **Personalisation:** Customise your name, assistant name, personality, voice speed, interests, and shortcuts.
- **AI Chat:** Interact with a local AI model through text and voice.
- **Voice Recognition:** Offline speech-to-text using Vosk.
- **Text-to-Speech:** Voice responses using pyttsx3.
- **Desktop Automation:** Open supported applications and websites using predefined safe commands.
- **Smart Reminders:** Create reminders using natural language and receive notifications.
- **PDF Assistant:** Upload PDF files, ask questions, summarise, and explain content.
- **Conversation History:** Maintain separate conversations for individual users.
- **Local Processing:** Uses a local LLM through Ollama without requiring a cloud AI API key.

## 🛠️ Technologies Used

| Technology | Purpose |
|---|---|
| Python | Core programming language |
| CustomTkinter | Desktop GUI |
| Ollama | Local AI model |
| Llama 3.2 (1B) | Language model |
| Vosk | Speech recognition |
| pyttsx3 | Text-to-speech |
| SQLite | Database |
| PyMuPDF | PDF processing |
| PyInstaller | Windows executable |
| Inno Setup | Windows installer |

## 💻 System Requirements

- Windows 10/11
- Python 3.11 (recommended by the project setup)
- Ollama
- Internet connection for initial downloads
- Microphone for voice interaction

## 🚀 Installation

### 1. Install Python

Download Python from:

https://www.python.org/downloads/

Python 3.11 is the recommended setup version.

### 2. Install Ollama

Download Ollama:

https://ollama.com/download

### 3. Clone the Repository

```bash
git clone https://github.com/harshitavishwakarma31/JARVIS-AI-Assistant.git
cd JARVIS-AI-Assistant/JARVIS-AI-Assistant
```

### 4. Set Up the Environment

```powershell
powershell -ExecutionPolicy Bypass -File setup_windows.ps1
```

### 5. Download the AI Model

```bash
ollama pull llama3.2:1b
```

### 6. Run the Health Check

```powershell
.\venv\Scripts\python.exe main.py --check
```

### 7. Launch JARVIS

```powershell
.\venv\Scripts\python.exe main.py
```

Alternatively, use:

```bash
run_jarvis.bat
```

## 🧪 Running Tests

Run the automated test suite:

```bash
python -m pytest -v
```

## 📦 Build Windows Executable

Activate the virtual environment:

```powershell
.\venv\Scripts\activate
```

Run the build script:

```bash
build_exe.bat
```

The executable will be generated inside:

```text
dist/JARVIS/JARVIS.exe
```

### Create an Installer

1. Install Inno Setup.
2. Open `installer.iss`.
3. Select Compile.
4. Find `JARVIS-Setup.exe` in the Output folder.

**Note:** Ollama and the required AI model must be installed separately on another computer. The installer does not automatically install them.

## 🎙️ Example Voice Commands

- "Open YouTube"
- "Search for Python tutorials"
- "What time is it?"
- "Remind me to drink water in 20 minutes"
- "Show my reminders"

You can also ask JARVIS general questions through text or voice chat.

## 🏗️ Project Architecture

```text
                 JARVIS Desktop Application
                            |
                    CustomTkinter GUI
                            |
                 Dashboard / Chat Interface
                            |
          +-----------------+-----------------+
          |                 |                 |
      Login System       AI Assistant      Voice System
          |                 |                 |
      AuthService      Command Handler      Vosk STT
          |                 |                 |
        SQLite         Ollama LLM          pyttsx3 TTS
                            |
                       PDF Assistant
                            |
                         PyMuPDF
```

## 🔒 Privacy and Security

- Passwords are stored using salted PBKDF2 hashing.
- User conversations and reminders are stored separately.
- Desktop automation uses predefined commands.
- AI-generated responses are not directly executed as system commands.
- AI processing is designed around local services.

## 👩‍💻 Developer

**Harshita Vishwakarma**

B.Tech – Computer Science and Engineering

GitHub: https://github.com/harshitavishwakarma31

---

⭐ If you find this project interesting, consider giving the repository a star!