from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
import re
from typing import Any

import requests


DEFAULT_MODEL = "qwen2.5:7b"
DEFAULT_OLLAMA_URL = "http://localhost:11434"
PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "translate_prompt.txt"
THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.IGNORECASE | re.DOTALL)


class TranslationError(RuntimeError):
    pass


class TranslationBackend(ABC):
    @abstractmethod
    def translate(self, text: str, target_language: str, model: str) -> str:
        raise NotImplementedError


def load_prompt_template() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


class OllamaBackend(TranslationBackend):
    def __init__(
        self,
        base_url: str = DEFAULT_OLLAMA_URL,
        timeout: int = 180,
        prompt_template: str | None = None,
        disable_thinking: bool = True,
    ) -> None:
        if not base_url.startswith(("http://", "https://")):
            base_url = f"http://{base_url}"
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.prompt_template = prompt_template or load_prompt_template()
        self.disable_thinking = disable_thinking
        self.session = requests.Session()

    def list_models(self) -> list[str]:
        try:
            response = self.session.get(f"{self.base_url}/api/tags", timeout=15)
            response.raise_for_status()
        except requests.RequestException as exc:
            raise TranslationError(
                f"Could not connect to Ollama at {self.base_url}. Is Ollama running?"
            ) from exc

        payload = response.json()
        models = payload.get("models", [])
        names = [str(model.get("name", "")) for model in models if model.get("name")]
        return sorted(names)

    def validate_model(self, model: str) -> None:
        models = self.list_models()
        if models and model not in models:
            available = ", ".join(models)
            raise TranslationError(f"Ollama model '{model}' was not found. Available models: {available}")

    def build_prompt(self, text: str, target_language: str) -> str:
        return self.prompt_template.format(target_language=target_language, text=text)

    @staticmethod
    def clean_translation(content: str) -> str:
        content = THINK_BLOCK_RE.sub("", content)
        return content.strip()

    @staticmethod
    def extract_response_text(data: dict[str, Any]) -> str:
        message = data.get("message")
        if isinstance(message, dict):
            content = message.get("content")
            if isinstance(content, str):
                cleaned = OllamaBackend.clean_translation(content)
                if cleaned:
                    return cleaned

        # Defensive fallback for Ollama-style generate responses.
        response_text = data.get("response")
        if isinstance(response_text, str):
            cleaned = OllamaBackend.clean_translation(response_text)
            if cleaned:
                return cleaned

        thinking = message.get("thinking") if isinstance(message, dict) else None
        details = []
        if data.get("done_reason"):
            details.append(f"done_reason={data['done_reason']}")
        if isinstance(thinking, str):
            details.append(f"thinking_chars={len(thinking)}")
        detail_text = f" ({', '.join(details)})" if details else ""
        raise TranslationError(
            "Ollama returned no final translation"
            f"{detail_text}. For thinking models, use a recent Ollama version or keep thinking disabled."
        )

    def translate(self, text: str, target_language: str, model: str) -> str:
        prompt = self.build_prompt(text=text, target_language=target_language)
        payload: dict[str, Any] = {
            "model": model,
            "stream": False,
            "messages": [
                {
                    "role": "user",
                    "content": prompt,
                }
            ],
            "options": {
                "temperature": 0.2,
            },
        }
        if self.disable_thinking:
            payload["think"] = False

        try:
            response = self.session.post(f"{self.base_url}/api/chat", json=payload, timeout=self.timeout)
            response.raise_for_status()
        except requests.RequestException as exc:
            raise TranslationError(f"Ollama translation request failed: {exc}") from exc

        data = response.json()
        if not isinstance(data, dict):
            raise TranslationError("Ollama response was not a JSON object")
        return self.extract_response_text(data)
