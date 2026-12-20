"""Offline text-to-speech (pyttsx3) on its own worker thread so the GUI never freezes."""
import logging
import queue
import re
import threading


log = logging.getLogger(__name__)


def clean_for_speech(text: str) -> str:
    text = re.sub(r"```.*?```", " code block ", text, flags=re.S)
    text = re.sub(r"[*_#`>~|]", "", text)
    text = re.sub(r"https?://\S+", "link", text)
    return re.sub(r"\s+", " ", text).strip()[:1500]


class Speaker:
    def __init__(self):
        self._q: queue.Queue = queue.Queue()
        self._engine = None
        self._speaking = threading.Event()
        self._running = True
        self.available = True
        self._thread = threading.Thread(target=self._worker, daemon=True)
        self._thread.start()

    def is_speaking(self) -> bool:
        return self._speaking.is_set()

    def speak(self, text: str, rate: int = 175,
              on_done=None):
        text = clean_for_speech(text)
        if not text:
            if on_done:
                on_done()
            return
        self._q.put((text, rate, on_done))

    def stop(self):
        while not self._q.empty():
            try:
                self._q.get_nowait()
            except queue.Empty:
                break
        engine = self._engine
        if engine is not None:
            try:
                engine.stop()
            except Exception:
                pass

    def shutdown(self):
        self._running = False
        self.stop()
        self._q.put(None)

    def _worker(self):
        while self._running:
            item = self._q.get()
            if item is None:
                break
            text, rate, on_done = item
            self._speaking.set()
            try:
                import pyttsx3
                self._engine = pyttsx3.init()  # fresh engine each time = most reliable on Windows
                self._engine.setProperty("rate", int(rate))
                self._engine.setProperty("volume", 1.0)
                self._engine.say(text)
                self._engine.runAndWait()
            except Exception as exc:
                log.warning("Text-to-speech failed: %s", exc)
                self.available = False
            finally:
                self._engine = None
                self._speaking.clear()
                if on_done:
                    try:
                        on_done()
                    except Exception:
                        pass
