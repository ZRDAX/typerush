import random

import pytest

from typerush_core.generator import (
    SentenceGenerator,
    TextGenerator,
    WordListGenerator,
    text_generator,
)
from typerush_core.typing import TypingSession
from typerush_core.words import EASY_WORDS


def test_factory_picks_a_generator_for_each_difficulty() -> None:
    assert isinstance(text_generator("easy"), WordListGenerator)
    assert isinstance(text_generator("medium"), WordListGenerator)
    assert isinstance(text_generator("hard"), SentenceGenerator)
    assert isinstance(text_generator("desconhecido"), WordListGenerator)


def test_generated_texts_change_every_time() -> None:
    generator = text_generator("medium")
    texts = {generator.generate() for _ in range(50)}

    assert len(texts) == 50


def test_recent_words_are_not_repeated_close_together() -> None:
    generator = WordListGenerator(EASY_WORDS, 200, rng=random.Random(7))
    words = generator.generate().split()

    assert len(words) == 200
    for index, word in enumerate(words):
        assert word not in words[max(0, index - 15) : index]


def test_easy_texts_are_lowercase_words_without_punctuation() -> None:
    text = text_generator("easy", rng=random.Random(1)).generate()

    assert text == text.lower()
    assert all(character.isalpha() or character == " " for character in text)
    assert text.isascii()


def test_hard_texts_are_sentences_with_capitals_and_punctuation() -> None:
    text = text_generator("hard", rng=random.Random(3)).generate()

    assert text[0].isupper()
    assert text[-1] in ".!?"
    assert len(text.split()) == 22


def test_generated_text_can_be_typed_by_the_engine() -> None:
    text = text_generator("hard", rng=random.Random(5)).generate()
    session = TypingSession(text)
    for index, character in enumerate(text):
        metrics = session.type_character(character, now=index * 0.1)

    assert metrics.progress == 100.0
    assert metrics.accuracy == 100.0


def test_generator_rejects_invalid_configuration() -> None:
    with pytest.raises(TypeError):
        TextGenerator(["a", "b"], 3)  # type: ignore[abstract]
    with pytest.raises(ValueError):
        WordListGenerator(["sozinha"], 3)
    with pytest.raises(ValueError):
        WordListGenerator(["a", "b"], 0)
