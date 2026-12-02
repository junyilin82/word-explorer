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


def todays_session(
    store: Store, bank: WordBank, today: date, rng: random.Random
) -> Session:
    session = store.get_lesson(today)
    if session is not None:
        return session
    grade = weekly.current_grade(store)
    words = bank.next_words(grade, store.introduced_words(), WORDS_PER_DAY)
    review = [
        bank.get(rng.choice(past))
        for days in REVIEW_AFTER_DAYS
        if (past := store.lesson_words_on(today - timedelta(days=days)))
    ]
    questions = [
        *build_warmup(review, bank.words, rng),
        *build_practice(words, bank.words, rng),
    ]
    try:
        return store.create_session(
            SessionKind.LESSON,
            today,
            weekly.week_start(today),
            grade,
            [w.word for w in words],
            questions,
        )
    except sqlite3.IntegrityError:
        # A concurrent request created today's session first.
        session = store.get_lesson(today)
        assert session is not None
        return session


def answer_question(
    store: Store, bank: WordBank, question_id: int, choice: int, now: datetime
) -> StoredQuestion:
    stored = _open_question(store, question_id, QuestionKind.CHOICE)
    if not 0 <= choice < len(stored.question.options):
        raise InvalidChoiceError(choice)
    store.record_answer(question_id, choice, choice == stored.question.answer)
    return _finish(store, bank, stored, now)


def respond_to_question(
    store: Store,
    bank: WordBank,
    grader: Grader,
    question_id: int,
    response: str,
    now: datetime,
) -> StoredQuestion:
    stored = _open_question(store, question_id, QuestionKind.WRITTEN)
    question = stored.question
    assert question.rubric is not None
    grade = grader.grade(question.prompt, question.rubric, response)
    store.record_response(
        question_id, response, grade.feedback, grade.score, grade.score > 0
    )
    return _finish(store, bank, stored, now)


def spell_question(
    store: Store, bank: WordBank, question_id: int, attempt: str, now: datetime
) -> StoredQuestion:
    stored = _open_question(store, question_id, QuestionKind.SPELLING)
    correct = spelling_matches(attempt, stored.question.word)
    store.record_spelling(question_id, attempt, correct)
    return _finish(store, bank, stored, now)


def _open_question(
    store: Store, question_id: int, kind: QuestionKind
) -> StoredQuestion:
    stored = store.get_question(question_id)
    if stored is None:
        raise QuestionNotFoundError(question_id)
    if stored.question.kind != kind:
        raise WrongQuestionKindError(question_id)
    if stored.answered:
        raise AlreadyAnsweredError(question_id)
    return stored


def _finish(
    store: Store, bank: WordBank, stored: StoredQuestion, now: datetime
) -> StoredQuestion:
    if store.complete_if_all_answered(stored.session_id, now):
        session = store.get_session(stored.session_id)
        assert session is not None
        if session.kind == SessionKind.TEST:
            weekly.score_test(store, bank, session)
    answered = store.get_question(stored.id)
    assert answered is not None
    return answered
