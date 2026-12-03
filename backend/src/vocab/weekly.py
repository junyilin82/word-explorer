"""Weekend challenge: the weekly test, the Word Blitz game and leveling."""

import random
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from vocab import leveling
from vocab.grading import MAX_SCORE
from vocab.questions import Question, QuestionKind, build_blitz, build_test
from vocab.store import Session, SessionKind, Store, StoredQuestion
from vocab.words import WordBank

BLITZ_REVIEW_WORDS = 5


class NoWordsThisWeekError(Exception):
    pass


@dataclass(frozen=True)
class WeekStatus:
    week: date
    weekend_challenge: bool
    words: list[str]
    test: Session | None
    blitz_best: int | None
    catch_up_days: list[date]


def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def current_grade(store: Store) -> int:
    return store.grade(default=leveling.STARTING_GRADE)


def week_status(store: Store, today: date) -> WeekStatus:
    week = week_start(today)
    words = store.week_words(week)
    return WeekStatus(
        week=week,
        # Weekends are for the challenge, unless there's nothing to review yet.
        weekend_challenge=today.weekday() >= 5 and bool(words),
        words=words,
        test=store.get_test(week),
        blitz_best=store.blitz_best(week),
        catch_up_days=catch_up_days(store, today),
    )


def catch_up_days(store: Store, today: date) -> list[date]:
    """Weekdays earlier this week whose lesson was skipped or left unfinished.

    Days before the very first lesson don't count, and once the weekly test has
    started its words are fixed, so there's nothing left to catch up.
    """
    lesson_days = store.lesson_days()
    week = week_start(today)
    if not lesson_days or store.get_test(week) is not None:
        return []
    first = max(week, min(lesson_days))
    days = (first + timedelta(days=i) for i in range((today - first).days))
    return [d for d in days if d.weekday() < 5 and not lesson_days.get(d)]


def weekly_test(
    store: Store, bank: WordBank, today: date, rng: random.Random
) -> Session:
    week = week_start(today)
    session = store.get_test(week)
    if session is not None:
        return session
    words = [bank.get(w) for w in store.week_words(week)]
    if not words:
        raise NoWordsThisWeekError(week)
    questions = build_test(words, bank.words, rng)
    try:
        return store.create_session(
            SessionKind.TEST,
            today,
            week,
            current_grade(store),
            [w.word for w in words],
            questions,
        )
    except sqlite3.IntegrityError:
        # A concurrent request created this week's test first.
        session = store.get_test(week)
        assert session is not None
        return session


def score_test(store: Store, bank: WordBank, session: Session) -> None:
    """Saves the test score and moves the level when the results call for it."""
    store.set_score_percent(session.id, score_percent(session.questions))
    grade = current_grade(store)
    store.set_grade(
        leveling.next_grade(
            grade, store.test_scores_at_grade(grade), bank.grades[0], bank.grades[-1]
        )
    )


def score_percent(questions: list[StoredQuestion]) -> float:
    """A choice is worth one point; a written answer up to one point by its score.

    Spelling doesn't count, so a hard-to-spell week can't hold back the vocabulary
    level.
    """
    scored = [q for q in questions if q.question.kind != QuestionKind.SPELLING]
    points = sum(
        (q.score or 0) / MAX_SCORE
        if q.question.kind == QuestionKind.WRITTEN
        else float(bool(q.correct))
        for q in scored
    )
    return round(100 * points / len(scored), 1)


def blitz_deck(
    store: Store, bank: WordBank, today: date, rng: random.Random
) -> list[Question]:
    week = week_start(today)
    older = store.words_before(week)
    review = rng.sample(older, min(BLITZ_REVIEW_WORDS, len(older)))
    words = [bank.get(w) for w in [*store.week_words(week), *review]]
    return build_blitz(words, bank.words, rng)


def record_blitz(store: Store, today: date, score: int, now: datetime) -> int:
    """Saves a Word Blitz score and returns this week's best."""
    week = week_start(today)
    store.add_blitz_result(week, score, now)
    best = store.blitz_best(week)
    assert best is not None
    return best
