"""Creates the shared back-end objects once and hands them to the GUI."""
from dataclasses import dataclass

import config
from assistant.ai_brain import OllamaBrain
from assistant.auth import AuthService
from assistant.speech_to_text import SpeechRecognizer
from assistant.text_to_speech import Speaker
from database.database import Database


@dataclass
class Services:
    db: Database
    auth: AuthService
    brain: OllamaBrain
    stt: SpeechRecognizer
    tts: Speaker


def build_services() -> Services:
    config.ensure_directories()
    db = Database()
    return Services(db=db, auth=AuthService(db), brain=OllamaBrain(), stt=SpeechRecognizer(), tts=Speaker())
