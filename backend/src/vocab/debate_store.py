"""SQLite persistence for daily debates. The schema lives in `store._MIGRATIONS`."""

import json
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from vocab.debate_bank import Side, Stage


@dataclass(frozen=True)
class Turn:
    stage: Stage
    argument: str
    score: int
    did_well: str
    improve: str
    tip: str
    opponent_reply: str | None
    # This week's vocabulary words the kid used in the argument.
    vocab_words: tuple[str, ...]


@dataclass(frozen=True)
class Debate:
    id: int
    day: date
    topic: str
    skill: str
    grade: int
    warmup_choice: int | None
    warmup_correct: bool | None
    believed_side: Side | None
    side: Side | None
    turns: list[Turn]
    completed: bool


class DebateStore:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn
        self._conn.row_factory = sqlite3.Row

    def create(self, day: date, topic: str, skill: str, grade: int) -> Debate:
        """Raises sqlite3.IntegrityError if the day already has a debate."""
        with self._conn:
            cursor = self._conn.execute(
                "INSERT INTO debates (day, topic, skill, grade) VALUES (?, ?, ?, ?)",
                (day.isoformat(), topic, skill, grade),
            )
        debate = self.get(cursor.lastrowid or 0)
        assert debate is not None
        return debate

    def get(self, debate_id: int) -> Debate | None:
        return self._find("id = ?", (debate_id,))

    def get_on(self, day: date) -> Debate | None:
        return self._find("day = ?", (day.isoformat(),))

    def recent(self, limit: int) -> list[Debate]:
        rows = self._conn.execute(
            "SELECT * FROM debates ORDER BY day DESC LIMIT ?", (limit,)
        ).fetchall()
        return [self._to_debate(row) for row in rows]

    def record_warmup(self, debate_id: int, choice: int, correct: bool) -> None:
        with self._conn:
            self._conn.execute(
                "UPDATE debates SET warmup_choice = ?, warmup_correct = ? WHERE id = ?",
                (choice, correct, debate_id),
            )

    def record_side(self, debate_id: int, believed: Side, side: Side) -> None:
        with self._conn:
            self._conn.execute(
                "UPDATE debates SET believed_side = ?, side = ? WHERE id = ?",
                (believed, side, debate_id),
            )

    def add_turn(
        self, debate_id: int, turn: Turn, completed_at: datetime | None
    ) -> None:
        """Raises sqlite3.IntegrityError if the stage already has a turn."""
        with self._conn:
            self._conn.execute(
                "INSERT INTO debate_turns (debate_id, stage, argument, score, did_well,"
                " improve, tip, opponent_reply, vocab_words)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    debate_id,
                    turn.stage,
                    turn.argument,
                    turn.score,
                    turn.did_well,
                    turn.improve,
                    turn.tip,
                    turn.opponent_reply,
                    json.dumps(turn.vocab_words),
                ),
            )
            if completed_at is not None:
                self._conn.execute(
                    "UPDATE debates SET completed_at = ? WHERE id = ?",
                    (completed_at.isoformat(), debate_id),
                )

    def count(self) -> int:
        return self._conn.execute("SELECT COUNT(*) FROM debates").fetchone()[0]

    def used_topics(self) -> set[str]:
        return {r["topic"] for r in self._conn.execute("SELECT topic FROM debates")}

    def completed_days(self) -> set[date]:
        return {
            date.fromisoformat(r["day"])
            for r in self._conn.execute(
                "SELECT day FROM debates WHERE completed_at IS NOT NULL"
            )
        }

    def flipped_count(self) -> int:
        """Completed debates argued for the side the kid didn't believe."""
        return self._conn.execute(
            "SELECT COUNT(*) FROM debates"
            " WHERE completed_at IS NOT NULL AND side != believed_side"
        ).fetchone()[0]

    def points(self) -> int:
        """Correct warm-ups plus the coach's scores for every turn."""
        warmups = self._conn.execute(
            "SELECT COUNT(*) FROM debates WHERE warmup_correct = 1"
        ).fetchone()[0]
        scores = self._conn.execute(
            "SELECT COALESCE(SUM(score), 0) FROM debate_turns"
        ).fetchone()[0]
        return warmups + scores

    def vocab_word_count(self) -> int:
        """Vocabulary words used, each counted once per debate."""
        return self._conn.execute(
            "SELECT COUNT(*) FROM (SELECT DISTINCT debate_id, value"
            " FROM debate_turns, json_each(debate_turns.vocab_words))"
        ).fetchone()[0]

    def _find(self, where: str, params: tuple) -> Debate | None:
        row = self._conn.execute(
            f"SELECT * FROM debates WHERE {where}", params
        ).fetchone()
        return row and self._to_debate(row)

    def _to_debate(self, row: sqlite3.Row) -> Debate:
        turns = self._conn.execute(
            "SELECT * FROM debate_turns WHERE debate_id = ? ORDER BY rowid",
            (row["id"],),
        ).fetchall()
        return Debate(
            id=row["id"],
            day=date.fromisoformat(row["day"]),
            topic=row["topic"],
            skill=row["skill"],
            grade=row["grade"],
            warmup_choice=row["warmup_choice"],
            warmup_correct=_bool(row["warmup_correct"]),
            believed_side=row["believed_side"] and Side(row["believed_side"]),
            side=row["side"] and Side(row["side"]),
            turns=[_to_turn(t) for t in turns],
            completed=row["completed_at"] is not None,
        )


def _to_turn(row: sqlite3.Row) -> Turn:
    return Turn(
        stage=Stage(row["stage"]),
        argument=row["argument"],
        score=row["score"],
        did_well=row["did_well"],
        improve=row["improve"],
        tip=row["tip"],
        opponent_reply=row["opponent_reply"],
        vocab_words=tuple(json.loads(row["vocab_words"])),
    )


def _bool(value: int | None) -> bool | None:
    return None if value is None else bool(value)
