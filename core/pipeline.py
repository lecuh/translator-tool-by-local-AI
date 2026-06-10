from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from core.checkpoint import TranslationCache
from core.epub_reader import iter_document_items, read_epub, validate_epub_input
from core.epub_writer import write_epub
from core.html_processor import count_translatable_segments, translate_html_document
from core.translator import TranslationBackend, TranslationError


ProgressCallback = Callable[[int, int, str], None]
LogCallback = Callable[[str], None]
CancelCallback = Callable[[], bool]


@dataclass
class TranslationResult:
    output_path: Path
    total_segments: int
    translated_count: int = 0
    cache_hits: int = 0
    failed_count: int = 0
    cancelled: bool = False


def _noop_log(_: str) -> None:
    return None


def _noop_progress(_: int, __: int, ___: str) -> None:
    return None


def _never_cancel() -> bool:
    return False


def translate_epub(
    input_path: Path,
    output_path: Path,
    target_language: str,
    model: str,
    backend: TranslationBackend,
    cache: Optional[TranslationCache] = None,
    use_cache: bool = True,
    retries: int = 2,
    log_callback: Optional[LogCallback] = None,
    progress_callback: Optional[ProgressCallback] = None,
    should_cancel: Optional[CancelCallback] = None,
) -> TranslationResult:
    input_path = Path(input_path)
    output_path = Path(output_path)
    log = log_callback or _noop_log
    progress = progress_callback or _noop_progress
    cancelled = should_cancel or _never_cancel

    validate_epub_input(input_path)
    if not target_language.strip():
        raise ValueError("Target language is required")
    if not model.strip():
        raise ValueError("Model name is required")

    if hasattr(backend, "validate_model"):
        backend.validate_model(model)

    log(f"Reading EPUB: {input_path}")
    book = read_epub(input_path)
    documents = list(iter_document_items(book))
    total_segments = sum(count_translatable_segments(item.get_content()) for item in documents)
    result = TranslationResult(output_path=output_path, total_segments=total_segments)

    log(f"Found {len(documents)} document files and {total_segments} text segments.")
    progress(0, total_segments, "Ready")

    done = 0

    def translate_segment(text: str, item_name: str) -> str:
        nonlocal done

        if cancelled():
            result.cancelled = True
            return text

        if use_cache and cache:
            cached = cache.get(text, target_language, model)
            if cached is not None:
                result.cache_hits += 1
                done += 1
                progress(done, total_segments, item_name)
                return cached

        last_error: Exception | None = None
        for attempt in range(retries + 1):
            try:
                translated = backend.translate(text, target_language, model)
                translated = translated.strip()
                if not translated:
                    raise TranslationError("Model returned an empty translation")
                if use_cache and cache:
                    cache.set(text, target_language, model, translated)
                result.translated_count += 1
                done += 1
                progress(done, total_segments, item_name)
                return translated
            except Exception as exc:
                last_error = exc
                if attempt < retries:
                    log(f"Retrying segment in {item_name} after error: {exc}")

        result.failed_count += 1
        done += 1
        progress(done, total_segments, item_name)
        log(f"Keeping original text in {item_name}; translation failed: {last_error}")
        return text

    for item in documents:
        if cancelled():
            result.cancelled = True
            break

        item_name = item.get_name()
        log(f"Translating {item_name}")
        translated_content, _ = translate_html_document(
            item.get_content(),
            lambda text, current_item=item_name: translate_segment(text, current_item),
        )
        item.set_content(translated_content)

        if result.cancelled:
            break

    if result.cancelled:
        log("Translation cancelled. Cache has been saved for completed segments.")
        return result

    write_epub(book, output_path)
    log(f"Saved translated EPUB: {output_path}")
    return result
