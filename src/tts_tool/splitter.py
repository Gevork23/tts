"""Разбиение текста на фрагменты для синтеза речи."""

from __future__ import annotations

import re

DEFAULT_MAX_CHARS = 650

_SENTENCE_END_RE = re.compile(r"(?<=[.!?…])\s+")
_WHITESPACE_RE = re.compile(r"\s+")


def normalize_text(text: str) -> str:
    """Схлопывает повторяющиеся пробелы и переводы строк."""
    return _WHITESPACE_RE.sub(" ", text).strip()


def _hard_split(word: str, max_chars: int) -> list[str]:
    """Делит слишком длинное слово на части не длиннее ``max_chars``."""
    return [word[i : i + max_chars] for i in range(0, len(word), max_chars)]


def _split_long_sentence(sentence: str, max_chars: int) -> list[str]:
    """Делит длинное предложение по словам на куски не длиннее лимита."""
    chunks: list[str] = []
    current = ""

    for word in sentence.split():
        parts = _hard_split(word, max_chars) if len(word) > max_chars else [word]
        for part in parts:
            candidate = f"{current} {part}".strip()
            if len(candidate) <= max_chars:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                current = part

    if current:
        chunks.append(current)
    return chunks


def split_text(text: str, max_chars: int = DEFAULT_MAX_CHARS) -> list[str]:
    """Разбивает текст на фрагменты длиной не более ``max_chars`` символов.

    Алгоритм сначала старается сохранять границы предложений и упаковывать
    несколько коротких предложений в один фрагмент. Только слишком длинные
    предложения делятся по словам (а слова длиннее лимита — по символам).

    Args:
        text: Исходный текст.
        max_chars: Максимальная длина одного фрагмента (должна быть > 0).

    Returns:
        Список непустых фрагментов. Для пустого текста возвращается ``[]``.

    Raises:
        ValueError: Если ``max_chars`` меньше 1.
    """
    if max_chars < 1:
        raise ValueError("max_chars должен быть положительным целым числом")

    normalized = normalize_text(text)
    if not normalized:
        return []

    sentences = _SENTENCE_END_RE.split(normalized)

    # Сначала получаем "атомарные" куски, каждый из которых укладывается в лимит.
    pieces: list[str] = []
    for sentence in sentences:
        if len(sentence) <= max_chars:
            pieces.append(sentence)
        else:
            pieces.extend(_split_long_sentence(sentence, max_chars))

    # Затем жадно упаковываем короткие предложения в общие фрагменты.
    chunks: list[str] = []
    current = ""
    for piece in pieces:
        candidate = f"{current} {piece}".strip()
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                chunks.append(current)
            current = piece
    if current:
        chunks.append(current)

    return chunks
