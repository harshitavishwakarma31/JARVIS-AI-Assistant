"""Environment health check: python main.py --check"""
import importlib
import sys

import config


def _pkg(label, name):
    try:
        importlib.import_module(name)
        return label, True, "installed"
    except ImportError:
        return label, False, "missing -> pip install -r requirements.txt"


def run_all_checks(speak=False) -> bool:
    config.ensure_directories()
    results = [("Python", sys.version_info[:2] == (3, 11), f"{sys.version.split()[0]} (3.11 recommended)")]
    for label, name in [("CustomTkinter", "customtkinter"), ("Vosk", "vosk"), ("SoundDevice", "sounddevice"),
                        ("pyttsx3", "pyttsx3"), ("Requests", "requests"), ("PyMuPDF", "fitz"),
                        ("Pillow", "PIL"), ("python-dotenv", "dotenv")]:
        results.append(_pkg(label, name))

    from assistant.speech_to_text import SpeechRecognizer
    results.append(("Microphone", SpeechRecognizer.microphone_ready(), "default input device"))
    results.append(("Vosk model", config.VOSK_MODEL_PATH.exists(), str(config.VOSK_MODEL_PATH)))
    try:
        import pyttsx3
        engine = pyttsx3.init()
        ok = bool(engine.getProperty("voices"))
        if ok and speak:
            engine.say("JARVIS text to speech is working.")
            engine.runAndWait()
        results.append(("Text-to-speech", ok, "voices found" if ok else "no voices installed"))
    except Exception as exc:
        results.append(("Text-to-speech", False, str(exc)))
    from assistant.ai_brain import OllamaBrain
    online, model_ok = OllamaBrain().status()
    results.append(("Ollama", online and model_ok,
                    "ready" if online and model_ok else
                    f"start Ollama and run: ollama pull {config.OLLAMA_MODEL}"))

    print(f"\n=== {config.APP_NAME} v{config.APP_VERSION} health check ===\n")
    for label, ok, msg in results:
        print(f"[ OK ] {label:<16}{msg}" if ok else f"[FAIL] {label:<16}{msg}")
    passed = sum(ok for _, ok, _ in results)
    print(f"\n{passed}/{len(results)} checks passed.\n")
    return passed == len(results)
