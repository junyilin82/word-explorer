from vocab.leveling import next_grade


def test_needs_two_tests_before_moving() -> None:
    assert next_grade(4, [95], 4, 6) == 4


def test_two_strong_tests_move_up() -> None:
    assert next_grade(4, [90, 85], 4, 6) == 5


def test_two_weak_tests_move_down() -> None:
    assert next_grade(5, [50, 59.9], 4, 6) == 4


def test_mixed_results_stay() -> None:
    assert next_grade(5, [95, 70], 4, 6) == 5
    assert next_grade(5, [50, 70], 4, 6) == 5


def test_only_the_last_two_tests_count() -> None:
    assert next_grade(4, [40, 90, 90], 4, 6) == 5


def test_never_leaves_available_grades() -> None:
    assert next_grade(6, [100, 100], 4, 6) == 6
    assert next_grade(4, [0, 0], 4, 6) == 4
