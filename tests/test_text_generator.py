import random

import pytest

from typerush_core.generator import (
    SentenceBankGenerator,
    TextGenerator,
    WordListGenerator,
    text_generator,
)
from typerush_core.sentences import EASY_SENTENCES, HARD_SENTENCES, MEDIUM_SENTENCES
from typerush_core.typing import TypingSession
from typerush_core.words import EASY_WORDS

ALL_SENTENCES = (EASY_SENTENCES, MEDIUM_SENTENCES, HARD_SENTENCES)


def test_factory_picks_the_generator_and_reuses_it() -> None:
    assert isinstance(text_generator("easy"), SentenceBankGenerator)
    assert isinstance(text_generator("hard", mode="words"), WordListGenerator)
    assert text_generator("medium") is text_generator("medium")
    assert text_generator("desconhecido") is text_generator("medium")


def test_texts_are_made_of_whole_sentences_from_the_bank() -> None:
    for level, bank in zip(("easy", "medium", "hard"), ALL_SENTENCES, strict=True):
        text = text_generator(level, rng=random.Random(1)).generate()
        rebuilt = ""
        for sentence in bank:
            if sentence in text:
                rebuilt += sentence
        assert text[0].isupper() and text[-1] in ".!?"
        assert len(rebuilt) == len(text.replace(". ", ".").replace("! ", "!").replace("? ", "?"))


def test_texts_reach_the_minimum_size_of_each_level() -> None:
    assert len(text_generator("easy", rng=random.Random(2)).generate()) >= 110
    assert len(text_generator("medium", rng=random.Random(2)).generate()) >= 170
    assert len(text_generator("hard", rng=random.Random(2)).generate()) >= 230


def test_sentences_do_not_come_back_soon() -> None:
    generator = SentenceBankGenerator(MEDIUM_SENTENCES, 170, rng=random.Random(7))
    used: list[str] = []
    for _ in range(10):
        text = generator.generate()
        sentences = [s for s in MEDIUM_SENTENCES if s in text]
        assert not set(sentences) & set(used[-(len(MEDIUM_SENTENCES) // 2) :])
        used.extend(sentences)


def test_consecutive_texts_are_different() -> None:
    generator = text_generator("easy", rng=random.Random(3))
    texts = [generator.generate() for _ in range(30)]

    assert len(set(texts)) == 30


def test_sentences_use_only_characters_typed_on_a_brazilian_keyboard() -> None:
    allowed = set(
        "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .,;:!?%$/()-"
        "áàâãéêíóôõúçÁÀÂÃÉÊÍÓÔÕÚÇ"
    )
    for bank in ALL_SENTENCES:
        for sentence in bank:
            assert set(sentence) <= allowed, sentence
            assert sentence[-1] in ".!?", sentence


def test_generated_text_can_be_typed_by_the_engine() -> None:
    text = text_generator("hard", rng=random.Random(5)).generate()
    session = TypingSession(text)
    for index, character in enumerate(text):
        metrics = session.type_character(character, now=index * 0.1)

    assert metrics.progress == 100.0
    assert metrics.accuracy == 100.0


def test_word_mode_still_avoids_recent_words() -> None:
    words = WordListGenerator(EASY_WORDS, 40, rng=random.Random(9)).generate().split()

    assert len(words) == 40
    for index, word in enumerate(words):
        assert word not in words[max(0, index - 15) : index]


def test_generator_rejects_invalid_configuration() -> None:
    with pytest.raises(TypeError):
        TextGenerator(["a", "b"])  # type: ignore[abstract]
    with pytest.raises(ValueError):
        SentenceBankGenerator(["Só uma."], 10)
    with pytest.raises(ValueError):
        WordListGenerator(["a", "b"], 0)
