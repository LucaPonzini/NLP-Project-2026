"""Model clients.

OllamaClient talks to a local Ollama server (free, no API key). Decoding is
deterministic: temperature 0 and a fixed seed. CallbackClient wraps a plain
function and is used in the tests and to check the evaluation pipeline with
known answers, without any model.

A client has one method, generate(prompt) -> dict with the keys
    text         raw model output (None on failure)
    latency_s    wall-clock seconds
    error        None, or a short error code
    prompt_tokens, output_tokens   token counts when the backend reports them
"""
from __future__ import annotations

import time
from typing import Callable

DEFAULT_HOST = "http://localhost:11434"


class OllamaClient:
    def __init__(self, model: str, host: str = DEFAULT_HOST, temperature: float = 0.0,
                 seed: int = 0, num_predict: int = 2048, num_ctx: int = 4096,
                 timeout: float = 900.0, json_mode: bool = True):
        self.model = model
        self.host = host.rstrip("/")
        self.timeout = timeout
        self.json_mode = json_mode
        self.options = {"temperature": temperature, "seed": seed,
                        "num_predict": num_predict, "num_ctx": num_ctx}

    def describe(self) -> dict:
        """Settings to store next to the results (reproducibility)."""
        return {"backend": "ollama", "model": self.model, "options": self.options,
                "json_mode": self.json_mode, "ollama_version": self.version()}

    def version(self) -> str | None:
        import requests
        try:
            return requests.get(f"{self.host}/api/version", timeout=10).json().get("version")
        except Exception:
            return None

    def generate(self, prompt: str) -> dict:
        import requests
        payload = {"model": self.model, "stream": False, "options": self.options,
                   "messages": [{"role": "user", "content": prompt}]}
        if self.json_mode:
            payload["format"] = "json"
        start = time.time()
        try:
            resp = requests.post(f"{self.host}/api/chat", json=payload, timeout=self.timeout)
        except requests.exceptions.ConnectionError:
            return self._fail("ollama_unreachable", start)
        except requests.exceptions.Timeout:
            return self._fail("timeout", start)
        if resp.status_code != 200:
            return self._fail(f"http_{resp.status_code}: {resp.text[:200]}", start)
        data = resp.json()
        return {"text": data.get("message", {}).get("content", ""),
                "latency_s": round(time.time() - start, 3), "error": None,
                "prompt_tokens": data.get("prompt_eval_count"),
                "output_tokens": data.get("eval_count")}

    @staticmethod
    def _fail(error: str, start: float) -> dict:
        return {"text": None, "latency_s": round(time.time() - start, 3), "error": error,
                "prompt_tokens": None, "output_tokens": None}


class CallbackClient:
    """A client that answers with fn(prompt) -> str. For tests and dry runs."""

    def __init__(self, fn: Callable[[str], str], name: str = "callback"):
        self.fn = fn
        self.name = name

    def describe(self) -> dict:
        return {"backend": "callback", "model": self.name}

    def generate(self, prompt: str) -> dict:
        start = time.time()
        text = self.fn(prompt)
        return {"text": text, "latency_s": round(time.time() - start, 3), "error": None,
                "prompt_tokens": None, "output_tokens": None}
