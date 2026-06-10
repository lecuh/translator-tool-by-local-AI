from __future__ import annotations

from pathlib import Path
from typing import Iterable

from ebooklib import ITEM_DOCUMENT, epub


def validate_epub_input(input_path: Path) -> None:
    if not input_path.exists():
        raise FileNotFoundError(f"Input file does not exist: {input_path}")
    if not input_path.is_file():
        raise ValueError(f"Input path is not a file: {input_path}")
    if input_path.suffix.lower() != ".epub":
        raise ValueError("Input must be an .epub file")


def read_epub(input_path: Path) -> epub.EpubBook:
    validate_epub_input(input_path)
    return epub.read_epub(str(input_path))


def is_nav_item(item: epub.EpubItem) -> bool:
    name = item.get_name().lower()
    properties = set(getattr(item, "properties", []) or [])
    return "nav" in properties or name.endswith("nav.xhtml") or name.endswith("toc.xhtml")


def iter_document_items(book: epub.EpubBook, include_nav: bool = False) -> Iterable[epub.EpubItem]:
    for item in book.get_items():
        if item.get_type() != ITEM_DOCUMENT:
            continue
        if not include_nav and is_nav_item(item):
            continue
        yield item
