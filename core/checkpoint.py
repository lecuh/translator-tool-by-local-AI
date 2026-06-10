from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Optional


class TranslationCache:
    """Small JSON cache keyed by original text, target language, and model."""

    def __init__(self, path: Path, load_existing: bool = True) -> None:
        self.path = Path(path)
        self._data: dict[str, str] = {}
        if load_existing:
            self.load()

    @staticmethod
    def make_key(text: str, target_language: str, model: str) -> str:
        raw = f"{model}\0{target_language}\0{text}".encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    def load(self) -> None:
        if not self.path.exists():
            return
        try:
            with self.path.open("r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, json.JSONDecodeError):
            self._data = {}
            return
        if isinstance(data, dict):
            self._data = {str(key): str(value) for key, value in data.items()}

    def get(self, text: str, target_language: str, model: str) -> Optional[str]:
        return self._data.get(self.make_key(text, target_language, model))

    def set(self, text: str, target_language: str, model: str, translated_text: str) -> None:
        self._data[self.make_key(text, target_language, model)] = translated_text
        self.save()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = self.path.with_suffix(self.path.suffix + ".tmp")
        with temp_path.open("w", encoding="utf-8") as handle:
            json.dump(self._data, handle, ensure_ascii=False, indent=2)
        temp_path.replace(self.path)
