from datetime import date

from vocab.progress import streak, xp

WED = date(2026, 12, 2)
TUE = date(2026, 12, 1)
MON = date(2026, 11, 30)
FRI = date(2026, 11, 27)
THU = date(2026, 11, 26)


def test_xp_is_ten_per_point() -> None:
    assert xp(0, 0, 0, 0, 0) == 0
    assert xp(7, 0, 0, 0, 0) == 70
    assert xp(7, 3, 0, 0, 0) == 100
    assert xp(0, 0, 0, 6, 0) == 60


def test_blitz_and_debate_vocab_words_are_worth_half() -> None:
    assert xp(0, 0, 4, 0, 0) == 20
    assert xp(0, 0, 0, 0, 3) == 15


def test_streak_is_zero_with_no_completed_days() -> None:
    assert streak(set(), WED) == 0


def test_streak_counts_consecutive_days_including_today() -> None:
    assert streak({MON, TUE, WED}, WED) == 3


def test_streak_stays_alive_before_todays_lesson() -> None:
    assert streak({MON, TUE}, WED) == 2


def test_streak_breaks_on_a_missed_weekday() -> None:
    assert streak({MON, WED}, WED) == 1


def test_weekend_does_not_break_streak() -> None:
    assert streak({THU, FRI, MON}, MON) == 3


def test_weekend_lessons_count_toward_streak() -> None:
    saturday = date(2026, 11, 28)
    assert streak({FRI, saturday, MON}, MON) == 3


def test_longest_streak_survives_a_break() -> None:
    from vocab.progress import longest_streak

    run = {THU, FRI, MON, TUE}
    assert longest_streak(run | {date(2026, 12, 9)}) == 4
    assert longest_streak(set()) == 0
