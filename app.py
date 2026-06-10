from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

from core.checkpoint import TranslationCache
from core.pipeline import TranslationResult, translate_epub
from core.translator import DEFAULT_MODEL, OllamaBackend


def language_slug(language: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "_", language.strip()).strip("_").lower()
    return slug or "translated"


def resolve_output_path(input_path: Path, output_arg: str, target_language: str) -> Path:
    output_path = Path(output_arg)
    if output_path.suffix.lower() == ".epub":
        return output_path
    return output_path / f"{input_path.stem}_{language_slug(target_language)}.epub"


def run_cli(args: argparse.Namespace) -> int:
    input_path = Path(args.input)
    output_path = resolve_output_path(input_path, args.output, args.target)

    cache = None
    if args.use_cache:
        cache_path = Path(args.cache_file) if args.cache_file else output_path.parent / ".epub_ai_translator_cache.json"
        cache = TranslationCache(cache_path, load_existing=args.resume)

    backend = OllamaBackend(base_url=args.ollama_url, timeout=args.timeout)

    def log(message: str) -> None:
        print(message, flush=True)

    def progress(done: int, total: int, current: str) -> None:
        print(f"[{done}/{total}] {current}", flush=True)

    try:
        result: TranslationResult = translate_epub(
            input_path=input_path,
            output_path=output_path,
            target_language=args.target,
            model=args.model,
            backend=backend,
            cache=cache,
            use_cache=args.use_cache,
            retries=args.retries,
            log_callback=log,
            progress_callback=progress,
        )
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if result.cancelled:
        print("Translation cancelled.")
        return 2

    print(f"Saved translated EPUB: {result.output_path}")
    print(f"Translated: {result.translated_count}, cache hits: {result.cache_hits}, failed: {result.failed_count}")
    return 0 if result.failed_count == 0 else 3


def run_gui() -> int:
    try:
        from PySide6.QtWidgets import QApplication
        from gui.main_window import MainWindow
    except ImportError as exc:
        print("PySide6 is required for the GUI. Install dependencies with: pip install -r requirements.txt", file=sys.stderr)
        print(f"Import error: {exc}", file=sys.stderr)
        return 1

    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="EPUB AI Translator")
    parser.add_argument("--input", help="Input .epub file")
    parser.add_argument("--target", help="Target language, for example Vietnamese")
    parser.add_argument("--model", default=os.environ.get("EPUB_AI_TRANSLATOR_MODEL", DEFAULT_MODEL))
    parser.add_argument("--output", help="Output .epub path or output folder")
    parser.add_argument("--ollama-url", default=os.environ.get("OLLAMA_HOST", "http://localhost:11434"))
    parser.add_argument("--cache-file", help="Optional JSON cache path")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--retries", type=int, default=2)
    parser.add_argument("--no-cache", action="store_true", help="Disable translation cache")
    parser.add_argument("--no-resume", action="store_true", help="Start with an empty cache for this run")
    parser.add_argument("--gui", action="store_true", help="Open the desktop GUI")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    cli_fields = [args.input, args.target, args.output]
    if args.gui or not any(cli_fields):
        return run_gui()

    if not all(cli_fields):
        parser.error("--input, --target, and --output are required for CLI translation")

    args.use_cache = not args.no_cache
    args.resume = not args.no_resume
    return run_cli(args)


if __name__ == "__main__":
    raise SystemExit(main())
