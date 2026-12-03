from vocab.badges import Stats, badges

NOTHING = Stats(0, 0, 0, 0, 0, 0, 0)


def _earned(stats: Stats) -> set[str]:
    return {b.id for b in badges(stats) if b.earned}


def test_nothing_earned_at_start() -> None:
    assert _earned(NOTHING) == set()
    assert len(badges(NOTHING)) == 7


def test_each_milestone_unlocks_its_badge() -> None:
    assert _earned(Stats(1, 1, 3, 0, 0, 0, 0)) == {"first-lesson"}
    assert _earned(Stats(7, 7, 21, 1, 0, 0, 0)) == {
        "first-lesson",
        "streak-7",
        "first-week",
    }
    assert "words-50" in _earned(Stats(17, 3, 50, 3, 0, 0, 0))
    assert "perfect-test" in _earned(Stats(5, 5, 15, 1, 1, 0, 0))


def test_thresholds_are_exact() -> None:
    assert "streak-7" not in _earned(Stats(6, 6, 18, 0, 0, 0, 0))
    assert "words-50" not in _earned(Stats(16, 3, 49, 0, 0, 0, 0))


def test_debate_badges() -> None:
    assert _earned(Stats(0, 0, 0, 0, 0, 1, 0)) == {"first-debate"}
    assert _earned(Stats(0, 0, 0, 0, 0, 3, 1)) == {"first-debate", "both-sides"}
