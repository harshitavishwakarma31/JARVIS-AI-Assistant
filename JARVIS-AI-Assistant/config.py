"""
config.py - central configuration for JARVIS.
Every setting lives here. Values can be overridden with a ".env" file.
"""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

FROZEN = getattr(sys, "frozen", False)  # True when running as a PyInstaller .exe

# Folder that holds the program (and the "models" folder).
BASE_DIR = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

APP_NAME = "JARVIS"
APP_VERSION = "1.0.0"
APP_TAGLINE = "Just A Rather Very Intelligent System"

# User data (database, PDFs). Installed apps may not write to their own folder,
# so the .exe version stores data in %APPDATA%\JARVIS.
if FROZEN:
    DATA_DIR = Path(os.getenv("APPDATA", str(BASE_DIR))) / "JARVIS"
else:
    DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"
PDF_DIR = DATA_DIR / "pdfs"
DB_PATH = DATA_DIR / "jarvis.db"

# --- Speech recognition (Vosk) ---
VOSK_MODEL_NAME = os.getenv("VOSK_MODEL_NAME", "vosk-model-small-en-us-0.15")
VOSK_MODEL_PATH = MODELS_DIR / VOSK_MODEL_NAME
VOSK_MODEL_URL = f"https://alphacephei.com/vosk/models/{VOSK_MODEL_NAME}.zip"
AUDIO_SAMPLE_RATE = 16000
AUDIO_CHANNELS = 1
AUDIO_BLOCK_SIZE = 4000
LISTEN_MAX_SECONDS = 15      # stop listening after this long
LISTEN_NO_SPEECH_SECONDS = 8  # give up if nobody speaks

# --- Local AI (Ollama) ---
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:1b")
OLLAMA_TIMEOUT = 180
OLLAMA_NUM_CTX = 4096
MAX_HISTORY_MESSAGES = 10
MAX_INPUT_CHARS = 1000

# --- PDF ---
MAX_PDF_MB = 25
PDF_CHUNK_SIZE = 1200
PDF_TOP_CHUNKS = 3
MAX_SUMMARY_CHARS = 6000

# --- Security / accounts ---
PASSWORD_ITERATIONS = 200_000
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_SECONDS = 30

# --- Safe desktop automation: ONLY these can be launched ---
APPROVED_APPS = {
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "calc": "calc.exe",
    "paint": "mspaint.exe",
    "file explorer": "explorer.exe",
    "explorer": "explorer.exe",
    "task manager": "taskmgr.exe",
    "snipping tool": "snippingtool.exe",
}
APPROVED_WEBSITES = {
    "youtube": "https://www.youtube.com",
    "google": "https://www.google.com",
    "gmail": "https://mail.google.com",
    "github": "https://github.com",
    "wikipedia": "https://www.wikipedia.org",
    "chrome": "https://www.google.com",
    "browser": "https://www.google.com",
    "web browser": "https://www.google.com",
}

# --- Personalisation ---
PERSONALITIES = {
    "friendly": "warm, friendly and encouraging",
    "professional": "polite, precise and professional",
    "witty": "witty, with light humour, like a refined British butler",
    "concise": "extremely concise and direct",
}
DEFAULT_PREFERENCES = {
    "assistant_name": "JARVIS",
    "personality": "friendly",
    "voice_rate": 175,
    "speak_replies": True,
    "model": OLLAMA_MODEL,
    "interests": "",
    "shortcuts": {},
}

THEME = {
    "bg_dark": "#050B18",
    "bg_panel": "#0B1730",
    "bg_card": "#101F3D",
    "border": "#1B3A6B",
    "accent": "#00E5FF",
    "accent_blue": "#2979FF",
    "accent_hover": "#1565C0",
    "text": "#E6F1FF",
    "text_muted": "#7F93B5",
    "success": "#00E676",
    "warning": "#FFC400",
    "error": "#FF5252",
}


def ensure_directories() -> None:
    for folder in (DATA_DIR, MODELS_DIR, PDF_DIR):
        folder.mkdir(parents=True, exist_ok=True)
