from __future__ import annotations

from pathlib import Path
from typing import Any

from ebooklib import epub


def validate_output_path(output_path: Path) -> None:
    if output_path.suffix.lower() != ".epub":
        raise ValueError("Output path must end with .epub")
    output_path.parent.mkdir(parents=True, exist_ok=True)


def ensure_toc_uids(book: epub.EpubBook) -> None:
    counter = 0

    def visit(node: Any) -> None:
        nonlocal counter
        if isinstance(node, (list, tuple)):
            for child in node:
                visit(child)
            return

        if hasattr(node, "uid") and not getattr(node, "uid", None):
            counter += 1
            node.uid = f"toc-{counter}"

    visit(getattr(book, "toc", ()))


def write_epub(book: epub.EpubBook, output_path: Path) -> None:
    validate_output_path(output_path)
    ensure_toc_uids(book)
    epub.write_epub(str(output_path), book)
