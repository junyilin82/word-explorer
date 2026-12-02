"""Game rules for XP and streaks."""

from datetime import date, timedelta

XP_PER_POINT = 10
XP_PER_BLITZ_WORD = 5


def xp(app_graded_correct: int, written_score_total: int, blitz_best_total: int) -> int:
    """A correct choice or spelling is worth one point; written answers earn their AI
    score.

    Word Blitz answers are quick, so they're worth half.
    """
    points = (app_graded_correct + written_score_total) * XP_PER_POINT
    return points + blitz_best_total * XP_PER_BLITZ_WORD


def streak(completed_days: set[date], today: date) -> int:
    """Counts consecutive completed days up to today.

    Lessons are weekdays only, so a skipped weekend doesn't break the streak, and a
    streak stays alive until today is over.
    """
    day = today if today in completed_days else today - timedelta(days=1)
    count = 0
    while day in completed_days or _is_weekend(day):
        count += day in completed_days
        day -= timedelta(days=1)
    return count


def _is_weekend(day: date) -> bool:
    return day.weekday() >= 5


def longest_streak(completed_days: set[date]) -> int:
    """The best streak ever, so a streak badge stays earned after a break."""
    return max((streak(completed_days, day) for day in completed_days), default=0)
