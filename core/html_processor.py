from __future__ import annotations

import re
from collections.abc import Callable

from bs4 import BeautifulSoup
from bs4.element import NavigableString, Tag


TARGET_TAGS = ("p", "h1", "h2", "h3", "h4", "li", "blockquote")
SKIP_PARENT_TAGS = ("script", "style", "nav", "metadata")
SKIP_TEXT = {"*", "...", "-", "--", "---", "—", "–", "·", "•"}


def parse_document(content: bytes | str) -> BeautifulSoup:
    try:
        return BeautifulSoup(content, "lxml-xml")
    except Exception:
        return BeautifulSoup(content, "html.parser")


def extract_text(tag: Tag) -> str:
    text = tag.get_text(" ", strip=True)
    text = re.sub(r"\s+([,.;:!?%])", r"\1", text)
    text = re.sub(r"([([{])\s+", r"\1", text)
    text = re.sub(r"\s+([])}])", r"\1", text)
    return text


def is_translatable_text(text: str) -> bool:
    stripped = " ".join(text.split())
    if not stripped:
        return False
    if stripped in SKIP_TEXT:
        return False
    if re.fullmatch(r"[\d\s.,;:!?()\[\]{}'\"/\\|+*=_%#$@~-]+", stripped):
        return False
    return any(char.isalpha() for char in stripped)


def iter_translatable_tags(soup: BeautifulSoup) -> list[tuple[Tag, str]]:
    segments: list[tuple[Tag, str]] = []
    for tag in soup.find_all(TARGET_TAGS):
        if tag.find_parent(SKIP_PARENT_TAGS):
            continue
        if tag.find(TARGET_TAGS):
            continue
        text = extract_text(tag)
        if is_translatable_text(text):
            segments.append((tag, text))
    return segments


def count_translatable_segments(content: bytes | str) -> int:
    soup = parse_document(content)
    return len(iter_translatable_tags(soup))


def replace_tag_text(tag: Tag, translated_text: str) -> None:
    tag.clear()
    tag.append(NavigableString(translated_text))


def translate_html_document(
    content: bytes | str,
    translate_text: Callable[[str], str],
) -> tuple[bytes, int]:
    soup = parse_document(content)
    translated_count = 0
    for tag, text in iter_translatable_tags(soup):
        translated_text = translate_text(text)
        replace_tag_text(tag, translated_text)
        translated_count += 1
    return soup.encode("utf-8"), translated_count
