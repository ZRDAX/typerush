"""Geração dos textos de treino e corrida.

Os textos são montados na hora a partir de "pedaços" sorteados: frases inteiras
(padrão) ou palavras soltas. Os pedaços usados há pouco não voltam logo, nem
dentro do mesmo texto nem no texto seguinte.
"""

from __future__ import annotations

import random
from abc import ABC, abstractmethod
from collections import deque
from collections.abc import Sequence

from typerush_core.sentences import EASY_SENTENCES, HARD_SENTENCES, MEDIUM_SENTENCES
from typerush_core.words import EASY_WORDS, HARD_WORDS, MEDIUM_WORDS


class TextGenerator(ABC):
    """Base dos geradores (Template Method).

    ``generate`` sempre faz as mesmas etapas: sortear pedaços que não foram
    usados recentemente, até o texto ficar do tamanho certo, e depois juntá-los.
    Cada subclasse decide quando o texto está completo (``_is_complete``) e
    como juntar os pedaços (``_compose``).
    """

    def __init__(self, pieces: Sequence[str], *, rng: random.Random | None = None) -> None:
        unique_pieces = list(dict.fromkeys(piece.strip() for piece in pieces if piece.strip()))
        if len(unique_pieces) < 2:
            raise ValueError("A lista precisa de pelo menos dois itens diferentes.")
        self._pieces = unique_pieces
        self._rng = rng or random.Random()
        # Memória dos últimos pedaços sorteados, mantida entre um texto e outro.
        self._recent: deque[str] = deque(maxlen=max(1, len(unique_pieces) // 2))

    def generate(self) -> str:
        chosen: list[str] = []
        while not self._is_complete(chosen):
            chosen.append(self._next_piece())
        return self._compose(chosen)

    def _next_piece(self) -> str:
        recent = set(self._recent)
        piece = self._rng.choice([piece for piece in self._pieces if piece not in recent])
        self._recent.append(piece)
        return piece

    @abstractmethod
    def _is_complete(self, chosen: list[str]) -> bool:
        """Diz se os pedaços escolhidos já formam um texto completo."""

    @abstractmethod
    def _compose(self, chosen: list[str]) -> str:
        """Junta os pedaços escolhidos no texto final."""


class SentenceBankGenerator(TextGenerator):
    """Junta frases prontas, com sentido, até atingir um tamanho mínimo."""

    def __init__(
        self,
        sentences: Sequence[str],
        min_characters: int,
        *,
        rng: random.Random | None = None,
    ) -> None:
        if min_characters < 1:
            raise ValueError("O texto precisa de pelo menos um caractere.")
        super().__init__(sentences, rng=rng)
        self._min_characters = min_characters

    def _is_complete(self, chosen: list[str]) -> bool:
        return len(self._compose(chosen)) >= self._min_characters

    def _compose(self, chosen: list[str]) -> str:
        return " ".join(chosen)


class WordListGenerator(TextGenerator):
    """Palavras soltas em minúsculas, sem pontuação (modo de aquecimento)."""

    def __init__(
        self,
        words: Sequence[str],
        word_count: int,
        *,
        rng: random.Random | None = None,
    ) -> None:
        if word_count < 1:
            raise ValueError("O texto precisa de pelo menos uma palavra.")
        super().__init__(words, rng=rng)
        self._word_count = word_count

    def _is_complete(self, chosen: list[str]) -> bool:
        return len(chosen) >= self._word_count

    def _compose(self, chosen: list[str]) -> str:
        return " ".join(chosen)


# Nome de cada nível como aparece nas telas.
DIFFICULTY_LABELS = {"easy": "Leve", "medium": "Intermediário", "hard": "Avançado"}
TEXT_MODE_LABELS = {"sentences": "Frases", "words": "Palavras"}

DIFFICULTY_TITLES = {
    "easy": "Frases leves",
    "medium": "Frases do dia a dia",
    "hard": "Frases avançadas",
}

_BANKS = {
    "easy": (EASY_SENTENCES, 110),
    "medium": (MEDIUM_SENTENCES, 170),
    "hard": (HARD_SENTENCES, 230),
}
_WORDS = {
    "easy": (EASY_WORDS, 20),
    "medium": (MEDIUM_WORDS, 25),
    "hard": (HARD_WORDS, 22),
}
# Um gerador por nível e modo: a memória de "usados há pouco" vale entre textos.
_shared: dict[tuple[str, str], TextGenerator] = {}


def text_generator(
    difficulty: str,
    *,
    mode: str = "sentences",
    rng: random.Random | None = None,
) -> TextGenerator:
    """Fábrica: devolve o gerador do nível (``medium`` se o nível for desconhecido).

    ``mode="sentences"`` (padrão) monta frases com sentido; ``mode="words"``
    usa palavras soltas. Sem ``rng``, o mesmo objeto é reaproveitado.
    """
    level = difficulty if difficulty in _BANKS else "medium"
    if rng is None and (level, mode) in _shared:
        return _shared[(level, mode)]
    if mode == "words":
        words, count = _WORDS[level]
        generator: TextGenerator = WordListGenerator(words, count, rng=rng)
    else:
        sentences, min_characters = _BANKS[level]
        generator = SentenceBankGenerator(sentences, min_characters, rng=rng)
    if rng is None:
        _shared[(level, mode)] = generator
    return generator
