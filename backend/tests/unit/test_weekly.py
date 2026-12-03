import random
from datetime import date, datetime

import pytest

from vocab import weekly
from vocab.lessons import todays_session
from vocab.questions import Level, Question, QuestionKind
from vocab.store import Session, SessionKind, Store, StoredQuestion
from vocab.words import load_word_bank

BANK = load_word_bank()
MON = date(2026, 11, 30)
WED = date(2026, 12, 2)
THU = date(2026, 12, 3)
FRI = date(2026, 12, 4)
SAT = date(2026, 12, 5)


def _stored(
    written: bool, correct: bool | None = None, score: int | None = None
) -> StoredQuestion:
    question = (
        Question("w", Level.CREATE, "p", rubric="r")
        if written
        else Question("w", Level.REMEMBER, "p", ("a", "b"), 0)
    )
    return StoredQuestion(1, 1, question, None, None, None, score, correct)


def _lesson(store: Store, day: date) -> list[str]:
    return todays_session(store, BANK, day, random.Random(1)).words


def _answer_all(store: Store, session: Session, all_correct: bool = True) -> None:
    for q in session.questions:
        if q.question.kind == QuestionKind.SPELLING:
            store.record_spelling(q.id, q.question.word, True)
        elif q.question.kind == QuestionKind.WRITTEN:
            score = 2 if all_correct else 0
            store.record_response(q.id, "answer", "fb", score, score > 0)
        else:
            right = q.question.answer
            assert right is not None
            store.record_answer(q.id, right if all_correct else -1, all_correct)
    assert store.complete_if_all_answered(session.id, datetime(2026, 12, 5))


def test_week_starts_on_monday() -> None:
    assert weekly.week_start(SAT) == MON
    assert weekly.week_start(MON) == MON


def test_score_percent_gives_written_answers_partial_credit() -> None:
    questions = [
        _stored(False, correct=True),
        _stored(False, correct=False),
        _stored(True, score=1),
        _stored(True, score=2),
    ]
    assert weekly.score_percent(questions) == 62.5


def test_weekend_challenge_needs_a_weekend_and_words(store: Store) -> None:
    assert not weekly.week_status(store, SAT).weekend_challenge
    words = _lesson(store, MON)
    assert not weekly.week_status(store, FRI).weekend_challenge
    status = weekly.week_status(store, SAT)
    assert status.weekend_challenge
    assert status.words == words


def test_weekly_test_is_created_once_per_week(store: Store) -> None:
    _lesson(store, MON)
    first = weekly.weekly_test(store, BANK, SAT, random.Random(1))
    second = weekly.weekly_test(store, BANK, date(2026, 12, 6), random.Random(2))
    assert first.id == second.id
    assert first.kind == SessionKind.TEST
    assert first.grade == 4


def test_weekly_test_needs_words(store: Store) -> None:
    with pytest.raises(weekly.NoWordsThisWeekError):
        weekly.weekly_test(store, BANK, SAT, random.Random(1))


def _take_test(store: Store, week_monday: date, all_correct: bool) -> None:
    _lesson(store, week_monday)
    saturday = week_monday.replace(day=week_monday.day + 5)
    test = weekly.weekly_test(store, BANK, saturday, random.Random(1))
    _answer_all(store, test, all_correct)
    finished = store.get_session(test.id)
    assert finished is not None
    weekly.score_test(store, BANK, finished)


def test_two_perfect_tests_level_up(store: Store) -> None:
    _take_test(store, date(2026, 11, 2), all_correct=True)
    assert weekly.current_grade(store) == 4
    _take_test(store, date(2026, 11, 9), all_correct=True)
    assert weekly.current_grade(store) == 5


def test_new_level_needs_fresh_results(store: Store) -> None:
    _take_test(store, date(2026, 11, 2), all_correct=True)
    _take_test(store, date(2026, 11, 9), all_correct=True)
    _take_test(store, date(2026, 11, 16), all_correct=True)
    assert weekly.current_grade(store) == 5


def test_lessons_after_level_up_use_next_grade(store: Store) -> None:
    _take_test(store, date(2026, 11, 2), all_correct=True)
    _take_test(store, date(2026, 11, 9), all_correct=True)
    words = _lesson(store, date(2026, 11, 16))
    assert all(BANK.get(w).grade == 5 for w in words)


def test_blitz_deck_mixes_this_week_with_older_words(store: Store) -> None:
    older = _lesson(store, date(2026, 11, 23))
    this_week = _lesson(store, MON)
    deck = weekly.blitz_deck(store, BANK, SAT, random.Random(1))
    words = {c.word for c in deck}
    assert set(this_week) <= words
    assert words - set(this_week) <= set(older)
    assert len(deck) == len(this_week) + len(older)


def test_record_blitz_returns_weeks_best(store: Store) -> None:
    now = datetime(2026, 12, 5, 10)
    assert weekly.record_blitz(store, SAT, 7, now) == 7
    assert weekly.record_blitz(store, SAT, 4, now) == 7
    assert weekly.week_status(store, SAT).blitz_best == 7
    assert store.blitz_best_total() == 7


def test_score_percent_ignores_spelling() -> None:
    spelling = StoredQuestion(
        2, 1, Question("w", Level.SPELL, "p"), None, "wrng", None, None, False
    )
    assert weekly.score_percent([_stored(False, correct=True), spelling]) == 100


def test_no_catch_up_before_the_first_lesson(store: Store) -> None:
    assert weekly.catch_up_days(store, THU) == []
    _lesson(store, WED)
    assert weekly.catch_up_days(store, THU) == [WED]


def test_catch_up_covers_skipped_and_unfinished_weekdays(store: Store) -> None:
    _answer_all(store, todays_session(store, BANK, MON, random.Random(1)))
    _lesson(store, WED)
    assert weekly.catch_up_days(store, FRI) == [date(2026, 12, 1), WED, THU]
    assert weekly.catch_up_days(store, SAT) == [date(2026, 12, 1), WED, THU, FRI]


def test_catch_up_stays_within_the_week(store: Store) -> None:
    _lesson(store, date(2026, 11, 24))
    assert weekly.catch_up_days(store, date(2026, 12, 1)) == [MON]


def test_no_catch_up_once_the_test_started(store: Store) -> None:
    _lesson(store, MON)
    weekly.weekly_test(store, BANK, SAT, random.Random(1))
    assert weekly.catch_up_days(store, SAT) == []
