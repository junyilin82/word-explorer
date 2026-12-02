"""Builds practice questions that climb Bloom's taxonomy."""

import dataclasses
import random
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

from vocab.words import Word

_OPTION_COUNT = 4
_TEST_EVALUATE_COUNT = 2
_TEST_SPELL_COUNT = 3
_CREATE_WORD_COUNT = 3
_NAMES = ("Maya", "Leo", "Zoe", "Sam", "Ava", "Ben", "Mia", "Noah")


class Level(StrEnum):
    REMEMBER = "remember"
    SPELL = "spell"
    UNDERSTAND = "understand"
    APPLY = "apply"
    ANALYZE = "analyze"
    EVALUATE = "evaluate"
    CREATE = "create"


class QuestionKind(StrEnum):
    CHOICE = "choice"
    SPELLING = "spelling"
    WRITTEN = "written"


@dataclass(frozen=True)
class Question:
    """A multiple-choice, spelling or AI-graded written question."""

    word: str
    level: Level
    prompt: str
    options: tuple[str, ...] = ()
    answer: int | None = None
    # What the AI grader needs to judge a written answer; never shown to the kid.
    rubric: str | None = None

    @property
    def kind(self) -> QuestionKind:
        if self.level == Level.SPELL:
            return QuestionKind.SPELLING
        if self.level in (Level.EVALUATE, Level.CREATE):
            return QuestionKind.WRITTEN
        return QuestionKind.CHOICE


def build_practice(
    day_words: list[Word], bank: list[Word], rng: random.Random
) -> list[Question]:
    """Returns one question per word per level, then one story using all words."""
    builders: list[Callable[[Word], Question]] = [
        lambda w: _remember(w, day_words, bank, rng),
        _spell,
        lambda w: _understand(w, rng),
        lambda w: _apply(w, day_words, bank, rng),
        lambda w: _analyze(w, rng),
        lambda w: _evaluate(w, rng),
    ]
    per_word = [build(word) for build in builders for word in day_words]
    return [*per_word, _create(day_words)] if day_words else per_word


def build_warmup(
    review_words: list[Word], bank: list[Word], rng: random.Random
) -> list[Question]:
    """Returns a meaning question for each word coming back for spaced review."""
    return [
        dataclasses.replace(q, prompt=f"🔁 Warm-up from before! {q.prompt}")
        for q in (_remember(w, [w], bank, rng) for w in review_words)
    ]


def build_blitz(
    words: list[Word], bank: list[Word], rng: random.Random
) -> list[Question]:
    """Returns quick "which word means this?" cards for the Word Blitz game."""
    cards = []
    for word in words:
        others = _distractor_words(word, words, bank, rng)
        options, answer = _shuffle(word.word, [w.word for w in others], rng)
        cards.append(Question(word.word, Level.REMEMBER, word.meaning, options, answer))
    rng.shuffle(cards)
    return cards


def build_test(
    week_words: list[Word], bank: list[Word], rng: random.Random
) -> list[Question]:
    """Returns one question per word at a random level, then written questions."""
    if not week_words:
        return []
    builders: list[Callable[[Word], Question]] = [
        lambda w: _remember(w, week_words, bank, rng),
        lambda w: _understand(w, rng),
        lambda w: _apply(w, week_words, bank, rng),
        lambda w: _analyze(w, rng),
    ]
    questions = [rng.choice(builders)(w) for w in week_words]
    questions += [
        _spell(w)
        for w in rng.sample(week_words, min(_TEST_SPELL_COUNT, len(week_words)))
    ]
    questions += [
        _evaluate(w, rng)
        for w in rng.sample(week_words, min(_TEST_EVALUATE_COUNT, len(week_words)))
    ]
    questions.append(
        _create(rng.sample(week_words, min(_CREATE_WORD_COUNT, len(week_words))))
    )
    order = list(Level)
    return sorted(questions, key=lambda q: order.index(q.level))


def _remember(
    word: Word, group: list[Word], bank: list[Word], rng: random.Random
) -> Question:
    others = _distractor_words(word, group, bank, rng)
    options, answer = _shuffle(word.meaning, [w.meaning for w in others], rng)
    return Question(
        word.word, Level.REMEMBER, f'What does "{word.word}" mean?', options, answer
    )


def _spell(word: Word) -> Question:
    # The app reads the word aloud; the meaning tells apart words that sound alike.
    return Question(
        word.word,
        Level.SPELL,
        f'Listen, then spell the word that means "{word.meaning}".',
    )


def spelling_matches(attempt: str, word: str) -> bool:
    return " ".join(attempt.split()).lower() == word.lower()


def _understand(word: Word, rng: random.Random) -> Question:
    options, answer = _shuffle(word.practice, list(word.misuses), rng)
    return Question(
        word.word,
        Level.UNDERSTAND,
        f'Which sentence uses "{word.word}" correctly?',
        options,
        answer,
    )


def _apply(
    word: Word, group: list[Word], bank: list[Word], rng: random.Random
) -> Question:
    others = _distractor_words(word, group, bank, rng)
    options, answer = _shuffle(word.word, [w.word for w in others], rng)
    return Question(
        word.word,
        Level.APPLY,
        f"Which word fits in the blank?\n{word.cloze}",
        options,
        answer,
    )


def _analyze(word: Word, rng: random.Random) -> Question:
    options, answer = _shuffle(word.odd_one_out, [word.word, *word.synonyms], rng)
    return Question(
        word.word,
        Level.ANALYZE,
        "Which word does NOT belong with the others?",
        options,
        answer,
    )


def _evaluate(word: Word, rng: random.Random) -> Question:
    name = rng.choice(_NAMES)
    used_correctly = rng.random() < 0.5
    sentence = (
        word.cloze.replace("___", word.word)
        if used_correctly
        else rng.choice(word.misuses)
    )
    verdict = "CORRECTLY" if used_correctly else "INCORRECTLY"
    expected = "yes" if used_correctly else "no"
    return Question(
        word.word,
        Level.EVALUATE,
        f'{name} said: "{sentence}"\n'
        f'Did {name} use "{word.word}" the right way? Say yes or no, and tell why.',
        rubric=(
            f'"{word.word}" ({word.part_of_speech}) means "{word.meaning}". '
            f"The sentence uses it {verdict}, so the right answer is {expected}. "
            "Full marks need the right yes/no AND a reason connected to the meaning."
        ),
    )


def _create(words: list[Word]) -> Question:
    names = ", ".join(w.word for w in words)
    meanings = "; ".join(f'"{w.word}" means "{w.meaning}"' for w in words)
    return Question(
        names,
        Level.CREATE,
        f"Write a sentence or a mini-story that uses all {len(words)} words: {names}.",
        rubric=(
            f"{meanings}. Full marks: every word is used with the right meaning and "
            "the writing makes sense. Partial: some words are used correctly."
        ),
    )


def _distractor_words(
    word: Word, group: list[Word], bank: list[Word], rng: random.Random
) -> list[Word]:
    """Prefers words from the same lesson or week, so the choices are familiar.

    Near-synonyms are skipped: two right answers in one question would be unfair.
    """
    peers = [w for w in group if w != word and not _similar(w, word)]
    peers = rng.sample(peers, min(len(peers), _OPTION_COUNT - 1))
    pool = [w for w in bank if w not in group and not _similar(w, word)]
    return peers + rng.sample(pool, _OPTION_COUNT - 1 - len(peers))


def _similar(a: Word, b: Word) -> bool:
    a_terms = {a.word, *a.synonyms}
    b_terms = {b.word, *b.synonyms}
    return bool(a_terms & b_terms)


def _shuffle(
    correct: str, distractors: list[str], rng: random.Random
) -> tuple[tuple[str, ...], int]:
    options = [correct, *distractors]
    rng.shuffle(options)
    return tuple(options), options.index(correct)
