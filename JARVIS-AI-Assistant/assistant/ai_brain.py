"""Local AI through Ollama (streaming), with personalised system prompts."""
import json
import threading

import requests

import config


class AIError(Exception):
    """User-friendly AI problem."""


class OllamaBrain:
    def __init__(self, url=config.OLLAMA_URL, model=config.OLLAMA_MODEL):
        self.url = url.rstrip("/")
        self.model = model

    def set_model(self, model: str):
        self.model = model or config.OLLAMA_MODEL

    def status(self) -> tuple[bool, bool]:
        """(server_online, model_installed)"""
        try:
            r = requests.get(f"{self.url}/api/tags", timeout=3)
            r.raise_for_status()
            names = [m["name"] for m in r.json().get("models", [])]
        except (requests.RequestException, ValueError):
            return False, False
        ok = any(n == self.model or n.split(":")[0] == self.model for n in names)
        return True, ok

    @staticmethod
    def build_system_prompt(display_name: str, prefs: dict) -> str:
        style = config.PERSONALITIES.get(prefs.get("personality"), config.PERSONALITIES["friendly"])
        prompt = (f"You are {prefs.get('assistant_name') or 'JARVIS'}, a {style} desktop voice assistant. "
                  f"The user's name is {display_name}. Answer in short, clear, simple English. "
                  "If you do not know something, say so honestly instead of guessing. "
                  "You cannot control the computer yourself; never claim you ran a command.")
        if prefs.get("interests"):
            prompt += f" The user is interested in: {prefs['interests'][:200]}."
        return prompt

    def chat(self, messages, system_prompt, on_token=None, cancel: threading.Event | None = None) -> str:
        payload = {
            "model": self.model, "stream": True,
            "messages": [{"role": "system", "content": system_prompt}] + messages,
            "options": {"num_ctx": config.OLLAMA_NUM_CTX, "temperature": 0.7},
        }
        text = ""
        try:
            with requests.post(f"{self.url}/api/chat", json=payload, stream=True,
                               timeout=config.OLLAMA_TIMEOUT) as r:
                if r.status_code == 404:
                    raise AIError(f"The model '{self.model}' is not installed. Run: ollama pull {self.model}")
                r.raise_for_status()
                for line in r.iter_lines():
                    if cancel and cancel.is_set():
                        break
                    if not line:
                        continue
                    data = json.loads(line)
                    if "error" in data:
                        raise AIError(f"The AI model reported an error: {data['error']}")
                    token = data.get("message", {}).get("content", "")
                    if token:
                        text += token
                        if on_token:
                            on_token(token)
                    if data.get("done"):
                        break
        except requests.ConnectionError:
            raise AIError("I can't reach Ollama. Please start the Ollama app and try again.")
        except requests.Timeout:
            raise AIError("The AI took too long to answer. Try a shorter question.")
        except requests.RequestException as exc:
            raise AIError(f"AI connection problem: {exc}")
        return text.strip() or "Sorry, I don't have an answer for that."

    # ---- PDF helpers ----
    def answer_from_document(self, question, chunks, system_prompt, on_token=None):
        excerpts = "\n\n---\n\n".join(chunks)
        prompt = ("Answer the question using ONLY the document excerpts below. If the answer is not "
                  "in them, say you could not find it in the document.\n\n"
                  f"EXCERPTS:\n{excerpts}\n\nQUESTION: {question}")
        return self.chat([{"role": "user", "content": prompt}], system_prompt, on_token)

    def summarize(self, text, system_prompt, on_token=None):
        prompt = f"Summarize this document in 5-7 clear bullet points:\n\n{text}"
        return self.chat([{"role": "user", "content": prompt}], system_prompt, on_token)

    def explain_simply(self, topic, chunks, system_prompt, on_token=None):
        excerpts = "\n\n---\n\n".join(chunks)
        prompt = ("Explain the following topic from the document in very simple English, as if "
                  "to a beginner. Use a short everyday example.\n\n"
                  f"TOPIC: {topic}\n\nDOCUMENT EXCERPTS:\n{excerpts}")
        return self.chat([{"role": "user", "content": prompt}], system_prompt, on_token)
