import random
from datetime import date, datetime

from vocab import reports
from vocab.debate_store import DebateStore
from vocab.lessons import todays_session
from vocab.questions import QuestionKind
from vocab.store import Store, WordAccuracy
from vocab.words import load_word_bank

BANK = load_word_bank()


def test_struggling_words_lowest_accuracy_first() -> None:
    accuracy = [
        WordAccuracy("easy", 4, 4),
        WordAccuracy("once", 1, 0),
        WordAccuracy("half", 4, 2),
        WordAccuracy("worst", 3, 0),
        WordAccuracy("most", 5, 1),
    ]
    words = [a.word for a in reports.struggling_words(accuracy, limit=10)]
    assert words == ["worst", "most", "half"]


def test_struggling_words_respects_limit() -> None:
    accuracy = [WordAccuracy(f"w{i}", 2, 0) for i in range(5)]
    assert len(reports.struggling_words(accuracy, limit=3)) == 3


def test_badge_stats_count_completed_lessons(
    store: Store, debate_store: DebateStore
) -> None:
    session = todays_session(store, BANK, date(2026, 12, 2), random.Random(1))
    for q in session.questions:
        if q.question.kind == QuestionKind.SPELLING:
            store.record_spelling(q.id, q.question.word, True)
        elif q.question.kind == QuestionKind.WRITTEN:
            store.record_response(q.id, "a", "fb", 1, True)
        else:
            store.record_answer(q.id, 0, False)
    store.complete_if_all_answered(session.id, datetime(2026, 12, 2, 17))

    stats = reports.badge_stats(store, debate_store)
    assert stats.lessons_completed == 1
    assert stats.best_streak == 1
    assert stats.words_learned == 3
    assert stats.tests_completed == 0
