"""Offline speech recognition with Vosk + SoundDevice."""
import json
import queue
import threading
import time

import config


class SpeechError(Exception):
    """User-friendly speech problem."""


class SpeechRecognizer:
    def __init__(self, model_path=config.VOSK_MODEL_PATH):
        self.model_path = model_path
        self._model = None
        self._lock = threading.Lock()
        self._stop = threading.Event()

    def model_exists(self) -> bool:
        return self.model_path.exists()

    @staticmethod
    def microphone_ready() -> bool:
        try:
            import sounddevice as sd
            idx = sd.default.device[0]
            if idx is None or idx < 0:
                return False
            sd.check_input_settings(device=idx, channels=config.AUDIO_CHANNELS,
                                    samplerate=config.AUDIO_SAMPLE_RATE)
            return True
        except Exception:
            return False

    def _load_model(self):
        with self._lock:
            if self._model is None:
                if not self.model_exists():
                    raise SpeechError(f"Speech model not found. Download it from {config.VOSK_MODEL_URL} "
                                      f"and unzip it into the 'models' folder.")
                from vosk import Model, SetLogLevel
                SetLogLevel(-1)
                self._model = Model(str(self.model_path))
        return self._model

    def stop(self):
        self._stop.set()

    def listen(self, on_partial=None) -> str:
        """Blocking: record until the speaker pauses; return text ('' if nothing heard)."""
        try:
            import sounddevice as sd
            from vosk import KaldiRecognizer
        except ImportError as exc:
            raise SpeechError(f"Missing package: {exc.name}. Run pip install -r requirements.txt")
        model = self._load_model()
        rec = KaldiRecognizer(model, config.AUDIO_SAMPLE_RATE)
        audio_q: queue.Queue = queue.Queue()
        self._stop.clear()

        def callback(indata, frames, t, status):
            audio_q.put(bytes(indata))

        start, heard, last_partial = time.time(), False, ""
        try:
            with sd.RawInputStream(samplerate=config.AUDIO_SAMPLE_RATE, blocksize=config.AUDIO_BLOCK_SIZE,
                                   dtype="int16", channels=config.AUDIO_CHANNELS, callback=callback):
                while not self._stop.is_set():
                    elapsed = time.time() - start
                    if elapsed > config.LISTEN_MAX_SECONDS or (not heard and elapsed > config.LISTEN_NO_SPEECH_SECONDS):
                        break
                    try:
                        data = audio_q.get(timeout=0.5)
                    except queue.Empty:
                        continue
                    if rec.AcceptWaveform(data):
                        text = json.loads(rec.Result()).get("text", "").strip()
                        if text:
                            return text
                    else:
                        partial = json.loads(rec.PartialResult()).get("partial", "")
                        if partial:
                            heard = True
                            if partial != last_partial and on_partial:
                                on_partial(partial)
                            last_partial = partial
        except sd.PortAudioError as exc:
            raise SpeechError(f"Microphone problem: {exc}. Check Windows Settings > Privacy > Microphone.")
        except Exception as exc:
            raise SpeechError(f"Microphone problem: {exc}")
        return json.loads(rec.FinalResult()).get("text", "").strip()
