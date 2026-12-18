import pytest

from tts_tool.splitter import normalize_text, split_text


def test_empty_text_returns_empty_list():
    assert split_text("") == []
    assert split_text("   \n\t  ") == []


def test_short_text_returns_single_chunk():
    assert split_text("Привет, мир!") == ["Привет, мир!"]


def test_whitespace_is_normalized():
    text = "Первая строка.\n\nВторая   строка."
    assert normalize_text(text) == "Первая строка. Вторая строка."
    assert split_text(text) == ["Первая строка. Вторая строка."]


def test_short_sentences_are_packed_together():
    text = "Первое предложение. Второе предложение. Третье предложение."
    chunks = split_text(text, max_chars=40)

    assert len(chunks) >= 1
    assert all(len(chunk) <= 40 for chunk in chunks)
    assert " ".join(chunks) == text


def test_chunks_never_exceed_limit_for_normal_text():
    text = " ".join(["слово"] * 100) + "."
    chunks = split_text(text, max_chars=30)

    assert len(chunks) > 1
    assert all(0 < len(chunk) <= 30 for chunk in chunks)
    assert " ".join(chunks) == text


def test_long_sentence_is_split_by_words_without_losing_content():
    text = "Очень длинное предложение без точек внутри " * 10 + "конец."
    chunks = split_text(text, max_chars=60)

    assert all(len(chunk) <= 60 for chunk in chunks)
    assert " ".join(chunks) == normalize_text(text)


def test_word_longer_than_limit_is_hard_split():
    long_word = "а" * 25
    chunks = split_text(f"начало {long_word} конец", max_chars=10)

    assert all(len(chunk) <= 10 for chunk in chunks)
    assert "".join(chunks).replace(" ", "") == f"начало{long_word}конец"


def test_sentence_boundaries_are_preferred():
    text = "Первое предложение. Второе предложение."
    chunks = split_text(text, max_chars=25)

    assert chunks == ["Первое предложение.", "Второе предложение."]


@pytest.mark.parametrize("max_chars", [0, -1, -100])
def test_invalid_max_chars_raises(max_chars):
    with pytest.raises(ValueError, match="max_chars"):
        split_text("Текст", max_chars=max_chars)
