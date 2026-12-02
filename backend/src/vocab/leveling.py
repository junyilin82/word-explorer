"""Moves the word level up or down based on weekly test scores."""

STARTING_GRADE = 4
LEVEL_UP_PERCENT = 85
LEVEL_DOWN_PERCENT = 60
TESTS_IN_A_ROW = 2


def next_grade(
    grade: int, scores_at_grade: list[float], lowest: int, highest: int
) -> int:
    """Returns the grade to teach next.

    `scores_at_grade` are test percentages taken at the current grade, oldest first,
    so a level change always needs fresh results at the new level.
    """
    recent = scores_at_grade[-TESTS_IN_A_ROW:]
    if len(recent) < TESTS_IN_A_ROW:
        return grade
    if all(s >= LEVEL_UP_PERCENT for s in recent):
        return min(grade + 1, highest)
    if all(s < LEVEL_DOWN_PERCENT for s in recent):
        return max(grade - 1, lowest)
    return grade
