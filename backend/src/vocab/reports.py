"""Progress summaries for the kid's collection page and the parent view."""

from vocab import progress
from vocab.badges import Stats
from vocab.debate_store import DebateStore
from vocab.store import Store, WordAccuracy

STRUGGLING_MIN_ATTEMPTS = 2


def badge_stats(store: Store, debates: DebateStore) -> Stats:
    lesson_days = store.completed_lesson_days()
    tests = store.test_history()
    return Stats(
        lessons_completed=len(lesson_days),
        best_streak=progress.longest_streak(lesson_days),
        words_learned=len(store.learned_words()),
        tests_completed=len(tests),
        perfect_tests=sum(t.score_percent == 100 for t in tests),
        debates_completed=len(debates.completed_days()),
        flipped_debates=debates.flipped_count(),
    )


def struggling_words(accuracy: list[WordAccuracy], limit: int) -> list[WordAccuracy]:
    """Words missed at least once in 2+ tries, lowest accuracy first."""
    missed = [
        a
        for a in accuracy
        if a.attempts >= STRUGGLING_MIN_ATTEMPTS and a.correct < a.attempts
    ]
    missed.sort(key=lambda a: (a.correct / a.attempts, -a.attempts, a.word))
    return missed[:limit]
