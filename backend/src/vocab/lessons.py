"""Daily lesson flow: pick today's words, build practice, grade answers."""

import random
import sqlite3
from datetime import date, datetime, timedelta

from vocab import weekly
from vocab.grading import Grader
from vocab.questions import (
    QuestionKind,
    build_practice,
    build_warmup,
    spelling_matches,
)
from vocab.store import Session, SessionKind, Store, StoredQuestion
from vocab.words import WordBank

WORDS_PER_DAY = 3
# Words come back for a warm-up question this many days after they were taught.
REVIEW_AFTER_DAYS = (7, 21)


class QuestionNotFoundError(Exception):
    pass


class AlreadyAnsweredError(Exception):
    pass


class InvalidChoiceError(Exception):
    pass


class WrongQuestionKindError(Exception):
    pass


class NotACatchUpDayError(Exception):
    pass


def todays_session(
    store: Store, bank: WordBank, today: date, rng: random.Random
) -> Session:
    return _lesson_on(store, bank, today, rng)


def catch_up_session(
    store: Store, bank: WordBank, day: date, today: date, rng: random.Random
) -> Session:
    if day not in weekly.catch_up_days(store, today):
        raise NotACatchUpDayError(day)
    return _lesson_on(store, bank, day, rng)


def _lesson_on(store: Store, bank: WordBank, day: date, rng: random.Random) -> Session:
    session = store.get_lesson(day)
    if session is not None:
        return session
    grade = weekly.current_grade(store)
    words = bank.next_words(grade, store.introduced_words(), WORDS_PER_DAY)
    review = [
        bank.get(rng.choice(past))
        for days in REVIEW_AFTER_DAYS
        if (past := store.lesson_words_on(day - timedelta(days=days)))
    ]
    questions = [
        *build_warmup(review, bank.words, rng),
        *build_practice(words, bank.words, rng),
    ]
    try:
        return store.create_session(
            SessionKind.LESSON,
            day,
            weekly.week_start(day),
            grade,
            [w.word for w in words],
            questions,
        )
    except sqlite3.IntegrityError:
        # A concurrent request created this day's session first.
        session = store.get_lesson(day)
        assert session is not None
        return session


def answer_question(
    store: Store, bank: WordBank, question_id: int, choice: int, now: datetime
) -> StoredQuestion:
    stored = _get_question(store, question_id, QuestionKind.CHOICE)
    if not 0 <= choice < len(stored.question.options):
        raise InvalidChoiceError(choice)
    correct = choice == stored.question.answer
    if _is_retry(stored):
        store.record_choice_retry(question_id, choice, correct)
        return _reload(store, question_id)
    store.record_answer(question_id, choice, correct)
    return _finish(store, bank, stored, now)


def respond_to_question(
    store: Store,
    bank: WordBank,
    grader: Grader,
    question_id: int,
    response: str,
    now: datetime,
) -> StoredQuestion:
    stored = _get_question(store, question_id, QuestionKind.WRITTEN)
    question = stored.question
    assert question.rubric is not None
    retry = _is_retry(stored)
    grade = grader.grade(question.prompt, question.rubric, response)
    if retry:
        store.record_response_retry(question_id, response, grade.feedback, grade.score)
        return _reload(store, question_id)
    store.record_response(
        question_id,
        response,
        grade.feedback,
        grade.score,
        grade.score > 0,
        grade.example_answer,
    )
    return _finish(store, bank, stored, now)


def spell_question(
    store: Store, bank: WordBank, question_id: int, attempt: str, now: datetime
) -> StoredQuestion:
    stored = _get_question(store, question_id, QuestionKind.SPELLING)
    correct = spelling_matches(attempt, stored.question.word)
    if _is_retry(stored):
        store.record_spelling_retry(question_id, attempt, correct)
        return _reload(store, question_id)
    store.record_spelling(question_id, attempt, correct)
    return _finish(store, bank, stored, now)


def _get_question(store: Store, question_id: int, kind: QuestionKind) -> StoredQuestion:
    stored = store.get_question(question_id)
    if stored is None:
        raise QuestionNotFoundError(question_id)
    if stored.question.kind != kind:
        raise WrongQuestionKindError(question_id)
    return stored


def _is_retry(stored: StoredQuestion) -> bool:
    """False for a first try; True for an allowed retry; raises when neither."""
    if not stored.answered:
        return False
    if stored.can_retry:
        return True
    raise AlreadyAnsweredError(stored.id)


def _reload(store: Store, question_id: int) -> StoredQuestion:
    stored = store.get_question(question_id)
    assert stored is not None
    return stored


def _finish(
    store: Store, bank: WordBank, stored: StoredQuestion, now: datetime
) -> StoredQuestion:
    if store.complete_if_all_answered(stored.session_id, now):
        session = store.get_session(stored.session_id)
        assert session is not None
        if session.kind == SessionKind.TEST:
            weekly.score_test(store, bank, session)
    return _reload(store, stored.id)
