import random

import pytest

from vocab.debate_bank import Side, load_debate_bank

BANK = load_debate_bank()


def test_bank_has_topics_for_each_grade() -> None:
    counts = {g: sum(t.grade == g for t in BANK.topics) for g in (4, 5, 6)}
    assert counts == {4: 40, 5: 30, 6: 30}


def test_topic_ids_and_motions_are_unique() -> None:
    assert len({t.id for t in BANK.topics}) == len(BANK.topics)
    assert len({t.motion.lower() for t in BANK.topics}) == len(BANK.topics)


@pytest.mark.parametrize("topic", BANK.topics, ids=lambda t: t.id)
def test_topic_entry_is_complete(topic) -> None:  # type: ignore[no-untyped-def]
    assert topic.motion.endswith(".")
    for side in Side:
        points = topic.background(side)
        assert len(points) == 3
        assert all(p.strip() for p in points)


@pytest.mark.parametrize("skill", BANK.skills, ids=lambda s: s.id)
def test_skill_check_has_a_valid_answer(skill) -> None:  # type: ignore[no-untyped-def]
    assert len(skill.check_options) == 3
    assert 0 <= skill.check_answer < len(skill.check_options)
    assert skill.explanation and skill.example


def test_skills_take_turns() -> None:
    count = len(BANK.skills)
    assert BANK.skill_for(0) == BANK.skill_for(count)
    assert BANK.skill_for(0) != BANK.skill_for(1)


def test_next_topic_stays_at_grade_until_used_up() -> None:
    rng = random.Random(1)
    grade4 = {t.id for t in BANK.topics if t.grade == 4}
    assert BANK.next_topic(4, set(), rng).grade == 4
    topic = BANK.next_topic(4, grade4, rng)
    assert topic.grade == 5


def test_next_topic_repeats_when_everything_is_used() -> None:
    every = {t.id for t in BANK.topics}
    assert BANK.next_topic(6, every, random.Random(1)).grade == 6
    assert BANK.next_topic(9, every, random.Random(1)).grade == 6


def test_side_other() -> None:
    assert Side.FOR.other == Side.AGAINST
    assert Side.AGAINST.other == Side.FOR
