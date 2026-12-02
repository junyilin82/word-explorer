"""Curated word bank, one JSON file per grade in `vocab/data`."""

import json
import re
from dataclasses import dataclass
from importlib import resources
from itertools import islice

_GRADE_FILE = re.compile(r"grade(\d+)\.json")


@dataclass(frozen=True)
class Word:
    word: str
    grade: int
    part_of_speech: str
    meaning: str
    example: str
    practice: str
    misuses: tuple[str, ...]
    cloze: str
    synonyms: tuple[str, ...]
    odd_one_out: str


class WordBank:
    def __init__(self, words_by_grade: dict[int, list[Word]]) -> None:
        self._by_grade = dict(sorted(words_by_grade.items()))
        self._by_word = {w.word: w for words in self._by_grade.values() for w in words}

    @property
    def grades(self) -> list[int]:
        return list(self._by_grade)

    @property
    def words(self) -> list[Word]:
        return list(self._by_word.values())

    def get(self, word: str) -> Word:
        return self._by_word[word]

    def next_words(self, grade: int, learned: set[str], count: int) -> list[Word]:
        """Returns the next unlearned words, moving up a grade when one runs out."""
        candidates = (
            w
            for g, words in self._by_grade.items()
            if g >= grade
            for w in words
            if w.word not in learned
        )
        return list(islice(candidates, count))


def load_word_bank() -> WordBank:
    words_by_grade: dict[int, list[Word]] = {}
    for entry in (resources.files("vocab") / "data").iterdir():
        match = _GRADE_FILE.fullmatch(entry.name)
        if not match:
            continue
        grade = int(match.group(1))
        words_by_grade[grade] = [
            _parse_word(raw, grade) for raw in json.loads(entry.read_text())
        ]
    return WordBank(words_by_grade)


def _parse_word(raw: dict, grade: int) -> Word:
    return Word(
        word=raw["word"],
        grade=grade,
        part_of_speech=raw["part_of_speech"],
        meaning=raw["meaning"],
        example=raw["example"],
        practice=raw["practice"],
        misuses=tuple(raw["misuses"]),
        cloze=raw["cloze"],
        synonyms=tuple(raw["synonyms"]),
        odd_one_out=raw["odd_one_out"],
    )
