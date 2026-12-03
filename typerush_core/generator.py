"""Geração de textos aleatórios para treino e corrida.

Cada texto é montado na hora a partir de uma lista de palavras, então
praticamente nunca se repete.
"""

from __future__ import annotations

import random
from abc import ABC, abstractmethod
from collections.abc import Sequence

from typerush_core.words import EASY_WORDS, HARD_WORDS, MEDIUM_WORDS


class TextGenerator(ABC):
    """Base dos geradores (Template Method).

    ``generate`` sempre faz as mesmas duas etapas: sortear as palavras sem
    repetir as mais recentes e depois montar o texto. Cada subclasse só
    decide como montar (``_compose``).
    """

    def __init__(
        self,
        words: Sequence[str],
        word_count: int,
        *,
        rng: random.Random | None = None,
    ) -> None:
        unique_words = list(dict.fromkeys(words))
        if len(unique_words) < 2:
            raise ValueError("A lista precisa de pelo menos duas palavras diferentes.")
        if word_count < 1:
            raise ValueError("O texto precisa de pelo menos uma palavra.")
        self._words = unique_words
        self._word_count = word_count
        self._rng = rng or random.Random()
        # Uma palavra só volta a aparecer depois de outras tantas.
        self._memory = min(len(unique_words) // 2, 15)

    @property
    def word_count(self) -> int:
        return self._word_count

    def generate(self) -> str:
        return self._compose(self._pick_words())

    def _pick_words(self) -> list[str]:
        picked: list[str] = []
        for _ in range(self._word_count):
            recent = set(picked[-self._memory :])
            choices = [word for word in self._words if word not in recent]
            picked.append(self._rng.choice(choices))
        return picked

    @abstractmethod
    def _compose(self, words: list[str]) -> str:
        """Junta as palavras sorteadas no texto final."""


class WordListGenerator(TextGenerator):
    """Palavras soltas em minúsculas, sem pontuação."""

    def _compose(self, words: list[str]) -> str:
        return " ".join(words)


class SentenceGenerator(TextGenerator):
    """Frases com letra maiúscula, vírgulas e pontuação no final."""

    endings = (".", ".", ".", "!", "?")

    def _compose(self, words: list[str]) -> str:
        sentences: list[str] = []
        position = 0
        while position < len(words):
            size = self._rng.randint(4, 9)
            sentence = words[position : position + size]
            position += size
            for index in range(len(sentence) - 1):
                if self._rng.random() < 0.12:
                    sentence[index] += ","
            sentences.append(
                sentence[0].capitalize() + "".join(f" {word}" for word in sentence[1:])
            )
            sentences[-1] += self._rng.choice(self.endings)
        return " ".join(sentences)


DIFFICULTY_TITLES = {
    "easy": "Palavras leves",
    "medium": "Palavras do dia a dia",
    "hard": "Frases avançadas",
}


def text_generator(difficulty: str, *, rng: random.Random | None = None) -> TextGenerator:
    """Fábrica: escolhe o gerador de cada nível (``medium`` se o nível for desconhecido)."""
    if difficulty == "easy":
        return WordListGenerator(EASY_WORDS, 20, rng=rng)
    if difficulty == "hard":
        return SentenceGenerator(HARD_WORDS, 22, rng=rng)
    return WordListGenerator(MEDIUM_WORDS, 25, rng=rng)
