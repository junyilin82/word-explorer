"""Badges the kid earns for milestones. Once earned, a badge stays earned."""

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Stats:
    lessons_completed: int
    best_streak: int
    words_learned: int
    tests_completed: int
    perfect_tests: int
    debates_completed: int
    flipped_debates: int


@dataclass(frozen=True)
class Badge:
    id: str
    icon: str
    title: str
    description: str
    earned: bool


@dataclass(frozen=True)
class _Rule:
    id: str
    icon: str
    title: str
    description: str
    earned: Callable[[Stats], bool]


_RULES = [
    _Rule(
        "first-lesson",
        "🌱",
        "First Steps",
        "Finish your first lesson",
        lambda s: s.lessons_completed >= 1,
    ),
    _Rule(
        "first-week",
        "📅",
        "Week One Wonder",
        "Finish your first weekly test",
        lambda s: s.tests_completed >= 1,
    ),
    _Rule(
        "streak-7",
        "🔥",
        "On Fire",
        "Learn 7 lesson days in a row",
        lambda s: s.best_streak >= 7,
    ),
    _Rule(
        "words-50",
        "📚",
        "Word Collector",
        "Learn 50 words",
        lambda s: s.words_learned >= 50,
    ),
    _Rule(
        "perfect-test",
        "🏆",
        "Perfect Score",
        "Get 100% on a weekly test",
        lambda s: s.perfect_tests >= 1,
    ),
    _Rule(
        "first-debate",
        "🎤",
        "First Debate",
        "Finish your first debate",
        lambda s: s.debates_completed >= 1,
    ),
    _Rule(
        "both-sides",
        "⚖️",
        "Both Sides",
        "Finish a debate arguing the side you don't believe",
        lambda s: s.flipped_debates >= 1,
    ),
]


def badges(stats: Stats) -> list[Badge]:
    return [
        Badge(r.id, r.icon, r.title, r.description, r.earned(stats)) for r in _RULES
    ]
