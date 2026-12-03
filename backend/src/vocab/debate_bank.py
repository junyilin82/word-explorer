"""Curated debate topics (one JSON file per grade) and warm-up debate skills."""

import json
import random
import re
from dataclasses import dataclass
from enum import StrEnum
from importlib import resources

_GRADE_FILE = re.compile(r"debate_grade(\d+)\.json")


class Side(StrEnum):
    FOR = "for"
    AGAINST = "against"

    @property
    def other(self) -> "Side":
        return Side.AGAINST if self == Side.FOR else Side.FOR


class Stage(StrEnum):
    """Steps of a debate, in order."""

    WARMUP = "warmup"
    SIDE = "side"
    OPENING = "opening"
    REBUTTAL = "rebuttal"
    CLOSING = "closing"
    JUDGE = "judge"
    DONE = "done"


@dataclass(frozen=True)
class Topic:
    id: str
    grade: int
    motion: str
    background_for: tuple[str, ...]
    background_against: tuple[str, ...]

    def background(self, side: Side) -> tuple[str, ...]:
        return self.background_for if side == Side.FOR else self.background_against


@dataclass(frozen=True)
class Skill:
    id: str
    name: str
    explanation: str
    example: str
    check_prompt: str
    check_options: tuple[str, ...]
    check_answer: int


class DebateBank:
    def __init__(self, topics: list[Topic], skills: list[Skill]) -> None:
        self._topics = {t.id: t for t in topics}
        self._skills = {s.id: s for s in skills}

    @property
    def topics(self) -> list[Topic]:
        return list(self._topics.values())

    @property
    def skills(self) -> list[Skill]:
        return list(self._skills.values())

    def topic(self, topic_id: str) -> Topic:
        return self._topics[topic_id]

    def skill(self, skill_id: str) -> Skill:
        return self._skills[skill_id]

    def skill_for(self, debates_so_far: int) -> Skill:
        """Skills take turns, one per debate."""
        return self.skills[debates_so_far % len(self._skills)]

    def next_topic(self, grade: int, used: set[str], rng: random.Random) -> Topic:
        """A random unused topic at the grade, moving up a grade when one runs out.

        Once every topic from that grade up is used, topics repeat.
        """
        grades = sorted({t.grade for t in self.topics if t.grade >= grade})
        for g in grades:
            fresh = [t for t in self.topics if t.grade == g and t.id not in used]
            if fresh:
                return rng.choice(fresh)
        closest = min(grades or [max(t.grade for t in self.topics)])
        return rng.choice([t for t in self.topics if t.grade == closest])


def load_debate_bank() -> DebateBank:
    data = resources.files("vocab") / "data"
    topics = []
    for entry in data.iterdir():
        match = _GRADE_FILE.fullmatch(entry.name)
        if match:
            grade = int(match.group(1))
            topics += [
                _parse_topic(raw, grade) for raw in json.loads(entry.read_text())
            ]
    skills = [
        _parse_skill(raw)
        for raw in json.loads((data / "debate_skills.json").read_text())
    ]
    return DebateBank(sorted(topics, key=lambda t: (t.grade, t.id)), skills)


def _parse_topic(raw: dict, grade: int) -> Topic:
    return Topic(
        id=raw["id"],
        grade=grade,
        motion=raw["motion"],
        background_for=tuple(raw["background_for"]),
        background_against=tuple(raw["background_against"]),
    )


def _parse_skill(raw: dict) -> Skill:
    return Skill(
        id=raw["id"],
        name=raw["name"],
        explanation=raw["explanation"],
        example=raw["example"],
        check_prompt=raw["check"]["prompt"],
        check_options=tuple(raw["check"]["options"]),
        check_answer=raw["check"]["answer"],
    )
