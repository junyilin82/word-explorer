import random

import pytest

from vocab.questions import (
    Level,
    Question,
    QuestionKind,
    build_blitz,
    build_practice,
    build_test,
    build_warmup,
    spelling_matches,
)
from vocab.words import load_word_bank

BANK = load_word_bank().words
DAY_WORDS = BANK[:3]
PER_WORD_LEVELS = [level for level in Level if level != Level.CREATE]


@pytest.fixture
def questions() -> list[Question]:
    return build_practice(DAY_WORDS, BANK, random.Random(7))


def _choice(questions: list[Question]) -> list[Question]:
    return [q for q in questions if q.kind == QuestionKind.CHOICE]


def test_one_question_per_word_per_level(questions: list[Question]) -> None:
    per_word = [q for q in questions if q.level != Level.CREATE]
    pairs = {(q.word, q.level) for q in per_word}
    assert pairs == {(w.word, level) for w in DAY_WORDS for level in PER_WORD_LEVELS}
    assert len(per_word) == len(pairs)


def test_ends_with_one_story_using_all_words(questions: list[Question]) -> None:
    create = questions[-1]
    assert create.level == Level.CREATE
    assert [q.level for q in questions].count(Level.CREATE) == 1
    for word in DAY_WORDS:
        assert word.word in create.prompt
        assert word.meaning in (create.rubric or "")


def test_questions_climb_the_levels_in_order(questions: list[Question]) -> None:
    order = list(Level)
    levels = [order.index(q.level) for q in questions]
    assert levels == sorted(levels)


def test_written_questions_have_rubric_and_no_options(
    questions: list[Question],
) -> None:
    written = [q for q in questions if q.kind == QuestionKind.WRITTEN]
    assert {q.level for q in written} == {Level.EVALUATE, Level.CREATE}
    for q in written:
        assert q.answer is None
        assert q.rubric


def test_options_are_distinct(questions: list[Question]) -> None:
    for q in _choice(questions):
        assert len(set(q.options)) == len(q.options)


def test_answer_points_at_correct_option(questions: list[Question]) -> None:
    words = {w.word: w for w in DAY_WORDS}
    expected = {
        Level.REMEMBER: lambda w: w.meaning,
        Level.UNDERSTAND: lambda w: w.practice,
        Level.APPLY: lambda w: w.word,
        Level.ANALYZE: lambda w: w.odd_one_out,
    }
    for q in _choice(questions):
        assert q.answer is not None
        assert q.options[q.answer] == expected[q.level](words[q.word])


def test_remember_and_apply_offer_todays_other_words(
    questions: list[Question],
) -> None:
    apply = next(q for q in questions if q.level == Level.APPLY)
    assert {w.word for w in DAY_WORDS} <= set(apply.options)
    assert len(apply.options) == 4


@pytest.mark.parametrize("seed", range(20))
def test_evaluate_rubric_matches_the_sentence_shown(seed: int) -> None:
    word = DAY_WORDS[0]
    q = next(
        q
        for q in build_practice(DAY_WORDS, BANK, random.Random(seed))
        if q.level == Level.EVALUATE and q.word == word.word
    )
    shows_misuse = any(m in q.prompt for m in word.misuses)
    assert ("INCORRECTLY" in (q.rubric or "")) == shows_misuse


def test_same_seed_builds_same_questions() -> None:
    first = build_practice(DAY_WORDS, BANK, random.Random(1))
    second = build_practice(DAY_WORDS, BANK, random.Random(1))
    assert first == second


def test_no_words_means_no_questions() -> None:
    assert build_practice([], BANK, random.Random(1)) == []


def test_warmup_asks_for_each_review_word_meaning() -> None:
    review = BANK[10:12]
    warmup = build_warmup(review, BANK, random.Random(3))
    assert [q.word for q in warmup] == [w.word for w in review]
    for q, word in zip(warmup, review, strict=True):
        assert q.level == Level.REMEMBER
        assert "Warm-up" in q.prompt
        assert q.answer is not None
        assert q.options[q.answer] == word.meaning


def test_blitz_card_shows_meaning_and_asks_for_word() -> None:
    cards = build_blitz(DAY_WORDS, BANK, random.Random(3))
    assert sorted(c.word for c in cards) == sorted(w.word for w in DAY_WORDS)
    meanings = {w.word: w.meaning for w in DAY_WORDS}
    for card in cards:
        assert card.prompt == meanings[card.word]
        assert card.answer is not None
        assert card.options[card.answer] == card.word
        assert len(set(card.options)) == 4


def test_weekly_test_covers_every_word_then_writing() -> None:
    week = BANK[:15]
    test = build_test(week, BANK, random.Random(5))
    choice = [q for q in test if q.kind == QuestionKind.CHOICE]
    assert sorted(q.word for q in choice) == sorted(w.word for w in week)
    levels = [q.level for q in test]
    assert levels.count(Level.SPELL) == 3
    assert levels.count(Level.EVALUATE) == 2
    assert levels.count(Level.CREATE) == 1
    order = list(Level)
    assert [order.index(lv) for lv in levels] == sorted(
        order.index(lv) for lv in levels
    )


def test_weekly_test_options_never_repeat() -> None:
    for q in build_test(BANK[:15], BANK, random.Random(5)):
        assert len(set(q.options)) == len(q.options)


def test_weekly_test_with_one_word_still_works() -> None:
    test = build_test(BANK[:1], BANK, random.Random(5))
    assert [q.level for q in test][-2:] == [Level.EVALUATE, Level.CREATE]


def test_weekly_test_with_no_words_is_empty() -> None:
    assert build_test([], BANK, random.Random(5)) == []


def test_distractors_skip_near_synonyms() -> None:
    bank = load_word_bank()
    pairs = [
        (bank.get("humble"), bank.get("modest")),
        (bank.get("enormous"), bank.get("vast")),
    ]
    for word, synonym in pairs:
        for seed in range(30):
            questions = build_practice([word], bank.words, random.Random(seed))
            for q in questions:
                if q.level not in (Level.REMEMBER, Level.APPLY):
                    continue
                assert synonym.word not in q.options
                assert synonym.meaning not in q.options


def test_spelling_question_gives_meaning_but_not_the_word(
    questions: list[Question],
) -> None:
    spelling = [q for q in questions if q.kind == QuestionKind.SPELLING]
    assert [q.word for q in spelling] == [w.word for w in DAY_WORDS]
    for q, word in zip(spelling, DAY_WORDS, strict=True):
        assert q.options == ()
        assert word.meaning in q.prompt
        assert word.word not in q.prompt


def test_spelling_ignores_case_and_extra_spaces() -> None:
    assert spelling_matches("  Reluctant ", "reluctant")
    assert not spelling_matches("reluctent", "reluctant")
    assert not spelling_matches("", "reluctant")
