"""SQLite persistence for lessons, weekly tests, answers and game results."""

import json
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

from vocab.grading import MAX_SCORE
from vocab.questions import Level, Question, QuestionKind

# Applied in order; PRAGMA user_version records how many have run. Never edit a
# shipped migration: append a new one.
_MIGRATIONS = [
    """
    CREATE TABLE IF NOT EXISTS sessions (
        id INTEGER PRIMARY KEY,
        day TEXT NOT NULL UNIQUE,
        completed_at TEXT
    );
    CREATE TABLE IF NOT EXISTS session_words (
        session_id INTEGER NOT NULL REFERENCES sessions(id),
        position INTEGER NOT NULL,
        word TEXT NOT NULL,
        PRIMARY KEY (session_id, position)
    );
    CREATE TABLE IF NOT EXISTS questions (
        id INTEGER PRIMARY KEY,
        session_id INTEGER NOT NULL REFERENCES sessions(id),
        position INTEGER NOT NULL,
        word TEXT NOT NULL,
        level TEXT NOT NULL,
        prompt TEXT NOT NULL,
        options TEXT NOT NULL,
        answer INTEGER,
        rubric TEXT,
        chosen INTEGER,
        response TEXT,
        feedback TEXT,
        score INTEGER,
        correct INTEGER
    );
    """,
    """
    CREATE TABLE sessions_v2 (
        id INTEGER PRIMARY KEY,
        kind TEXT NOT NULL,
        day TEXT NOT NULL,
        week TEXT NOT NULL,
        grade INTEGER,
        score_percent REAL,
        completed_at TEXT
    );
    INSERT INTO sessions_v2 (id, kind, day, week, completed_at)
        SELECT id, 'lesson', day, date(day, '-6 days', 'weekday 1'), completed_at
        FROM sessions;
    DROP TABLE sessions;
    ALTER TABLE sessions_v2 RENAME TO sessions;
    CREATE UNIQUE INDEX one_lesson_per_day ON sessions(day) WHERE kind = 'lesson';
    CREATE UNIQUE INDEX one_test_per_week ON sessions(week) WHERE kind = 'test';
    CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    CREATE TABLE blitz_results (
        id INTEGER PRIMARY KEY,
        week TEXT NOT NULL,
        score INTEGER NOT NULL,
        played_at TEXT NOT NULL
    );
    """,
    """
    ALTER TABLE questions ADD COLUMN retry_chosen INTEGER;
    ALTER TABLE questions ADD COLUMN retry_response TEXT;
    ALTER TABLE questions ADD COLUMN retry_feedback TEXT;
    ALTER TABLE questions ADD COLUMN retry_score INTEGER;
    ALTER TABLE questions ADD COLUMN retry_correct INTEGER;
    ALTER TABLE questions ADD COLUMN example_answer TEXT;
    """,
    """
    CREATE TABLE debates (
        id INTEGER PRIMARY KEY,
        day TEXT NOT NULL UNIQUE,
        topic TEXT NOT NULL,
        skill TEXT NOT NULL,
        grade INTEGER NOT NULL,
        warmup_choice INTEGER,
        warmup_correct INTEGER,
        believed_side TEXT,
        side TEXT,
        completed_at TEXT
    );
    CREATE TABLE debate_turns (
        debate_id INTEGER NOT NULL REFERENCES debates(id),
        stage TEXT NOT NULL,
        argument TEXT NOT NULL,
        score INTEGER NOT NULL,
        did_well TEXT NOT NULL,
        improve TEXT NOT NULL,
        tip TEXT NOT NULL,
        opponent_reply TEXT,
        vocab_words TEXT NOT NULL,
        PRIMARY KEY (debate_id, stage)
    );
    """,
]


class SessionKind(StrEnum):
    LESSON = "lesson"
    TEST = "test"


@dataclass(frozen=True)
class StoredQuestion:
    id: int
    session_id: int
    question: Question
    chosen: int | None
    response: str | None
    feedback: str | None
    score: int | None
    correct: bool | None
    # One more try after a miss, for learning. Scores and XP use the first try only.
    retry_chosen: int | None = None
    retry_response: str | None = None
    retry_feedback: str | None = None
    retry_score: int | None = None
    retry_correct: bool | None = None
    example_answer: str | None = None

    @property
    def answered(self) -> bool:
        """The first try is in; it's the one that counts."""
        return self.chosen is not None or self.response is not None

    @property
    def can_retry(self) -> bool:
        if not self.answered:
            return False
        match self.question.kind:
            case QuestionKind.CHOICE:
                return not self.correct and self.retry_chosen is None
            case QuestionKind.SPELLING:
                return not self.correct and not self.retry_correct
            case QuestionKind.WRITTEN:
                return (self.score or 0) < MAX_SCORE and self.retry_response is None

    @property
    def finished(self) -> bool:
        """Nothing left to do on this question, so the right answer can be shown."""
        if self.question.kind == QuestionKind.WRITTEN:
            # Revising a written answer is optional.
            return self.answered
        return self.answered and not self.can_retry


@dataclass(frozen=True)
class TestResult:
    week: date
    grade: int
    score_percent: float


@dataclass(frozen=True)
class WordAccuracy:
    word: str
    attempts: int
    correct: int


@dataclass(frozen=True)
class WrittenAnswer:
    day: date
    kind: SessionKind
    level: Level
    prompt: str
    response: str
    feedback: str
    score: int


@dataclass(frozen=True)
class Session:
    id: int
    kind: SessionKind
    day: date
    week: date
    grade: int | None
    words: list[str]
    questions: list[StoredQuestion]
    completed: bool
    score_percent: float | None


def migrate(conn: sqlite3.Connection) -> None:
    """Brings the schema up to date; run once at startup, before serving requests."""
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    for number, script in enumerate(_MIGRATIONS[version:], start=version + 1):
        conn.executescript(
            f"BEGIN IMMEDIATE; {script} PRAGMA user_version = {number}; COMMIT;"
        )


class Store:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn
        self._conn.row_factory = sqlite3.Row

    # Sessions

    def create_session(
        self,
        kind: SessionKind,
        day: date,
        week: date,
        grade: int,
        words: list[str],
        questions: list[Question],
    ) -> Session:
        with self._conn:
            session_id = self._conn.execute(
                "INSERT INTO sessions (kind, day, week, grade) VALUES (?, ?, ?, ?)",
                (kind, day.isoformat(), week.isoformat(), grade),
            ).lastrowid
            assert session_id is not None
            self._conn.executemany(
                "INSERT INTO session_words VALUES (?, ?, ?)",
                [(session_id, i, w) for i, w in enumerate(words)],
            )
            self._conn.executemany(
                "INSERT INTO questions (session_id, position, word, level, prompt,"
                " options, answer, rubric) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        session_id,
                        i,
                        q.word,
                        q.level,
                        q.prompt,
                        json.dumps(q.options),
                        q.answer,
                        q.rubric,
                    )
                    for i, q in enumerate(questions)
                ],
            )
        session = self.get_session(session_id)
        assert session is not None
        return session

    def get_session(self, session_id: int) -> Session | None:
        return self._find_session("id = ?", (session_id,))

    def get_lesson(self, day: date) -> Session | None:
        return self._find_session("kind = 'lesson' AND day = ?", (day.isoformat(),))

    def get_test(self, week: date) -> Session | None:
        return self._find_session("kind = 'test' AND week = ?", (week.isoformat(),))

    def _find_session(self, where: str, params: tuple) -> Session | None:
        row = self._conn.execute(
            f"SELECT * FROM sessions WHERE {where}", params
        ).fetchone()
        if row is None:
            return None
        words = [
            r["word"]
            for r in self._conn.execute(
                "SELECT word FROM session_words WHERE session_id = ? ORDER BY position",
                (row["id"],),
            )
        ]
        questions = [
            _to_stored_question(r)
            for r in self._conn.execute(
                "SELECT * FROM questions WHERE session_id = ? ORDER BY position",
                (row["id"],),
            )
        ]
        return Session(
            id=row["id"],
            kind=SessionKind(row["kind"]),
            day=date.fromisoformat(row["day"]),
            week=date.fromisoformat(row["week"]),
            grade=row["grade"],
            words=words,
            questions=questions,
            completed=row["completed_at"] is not None,
            score_percent=row["score_percent"],
        )

    def complete_if_all_answered(self, session_id: int, now: datetime) -> bool:
        """Marks the session complete; returns True only on the completing call."""
        with self._conn:
            cursor = self._conn.execute(
                "UPDATE sessions SET completed_at = ? WHERE id = ?"
                " AND completed_at IS NULL AND NOT EXISTS ("
                "  SELECT 1 FROM questions WHERE session_id = ?"
                "  AND chosen IS NULL AND response IS NULL)",
                (now.isoformat(), session_id, session_id),
            )
        return cursor.rowcount == 1

    def set_score_percent(self, session_id: int, percent: float) -> None:
        with self._conn:
            self._conn.execute(
                "UPDATE sessions SET score_percent = ? WHERE id = ?",
                (percent, session_id),
            )

    # Questions

    def get_question(self, question_id: int) -> StoredQuestion | None:
        row = self._conn.execute(
            "SELECT * FROM questions WHERE id = ?", (question_id,)
        ).fetchone()
        return None if row is None else _to_stored_question(row)

    def record_answer(self, question_id: int, chosen: int, correct: bool) -> None:
        with self._conn:
            self._conn.execute(
                "UPDATE questions SET chosen = ?, correct = ? WHERE id = ?",
                (chosen, correct, question_id),
            )

    def record_spelling(self, question_id: int, attempt: str, correct: bool) -> None:
        with self._conn:
            self._conn.execute(
                "UPDATE questions SET response = ?, correct = ? WHERE id = ?",
                (attempt, correct, question_id),
            )

    def record_response(
        self,
        question_id: int,
        response: str,
        feedback: str,
        score: int,
        correct: bool,
        example_answer: str | None = None,
    ) -> None:
        with self._conn:
            self._conn.execute(
                "UPDATE questions SET response = ?, feedback = ?, score = ?,"
                " correct = ?, example_answer = ? WHERE id = ?",
                (response, feedback, score, correct, example_answer, question_id),
            )

    def record_choice_retry(self, question_id: int, chosen: int, correct: bool) -> None:
        with self._conn:
            self._conn.execute(
                "UPDATE questions SET retry_chosen = ?, retry_correct = ? WHERE id = ?",
                (chosen, correct, question_id),
            )

    def record_spelling_retry(
        self, question_id: int, attempt: str, correct: bool
    ) -> None:
        with self._conn:
            self._conn.execute(
                "UPDATE questions SET retry_response = ?, retry_correct = ?"
                " WHERE id = ?",
                (attempt, correct, question_id),
            )

    def record_response_retry(
        self, question_id: int, response: str, feedback: str, score: int
    ) -> None:
        with self._conn:
            self._conn.execute(
                "UPDATE questions SET retry_response = ?, retry_feedback = ?,"
                " retry_score = ?, retry_correct = ? WHERE id = ?",
                (response, feedback, score, score > 0, question_id),
            )

    # Words

    def introduced_words(self) -> set[str]:
        return {r["word"] for r in self._conn.execute(_LESSON_WORDS)}

    def lesson_words_on(self, day: date) -> list[str]:
        return [
            r["word"]
            for r in self._conn.execute(
                f"{_LESSON_WORDS} AND day = ? ORDER BY position", (day.isoformat(),)
            )
        ]

    def week_words(self, week: date) -> list[str]:
        return [
            r["word"]
            for r in self._conn.execute(
                f"{_LESSON_WORDS} AND week = ? ORDER BY day, position",
                (week.isoformat(),),
            )
        ]

    def words_before(self, week: date) -> list[str]:
        return [
            r["word"]
            for r in self._conn.execute(
                f"{_LESSON_WORDS} AND week < ?", (week.isoformat(),)
            )
        ]

    def learned_words(self) -> list[str]:
        return [
            r["word"]
            for r in self._conn.execute(
                f"{_LESSON_WORDS} AND completed_at IS NOT NULL ORDER BY day, position"
            )
        ]

    # Progress

    def app_graded_correct_count(self) -> int:
        """Correct multiple-choice and spelling answers."""
        return self._conn.execute(
            "SELECT COUNT(*) FROM questions"
            f" WHERE correct = 1 AND level NOT IN {_AI_GRADED_LEVELS}"
        ).fetchone()[0]

    def spelling_accuracy(self) -> tuple[int, int]:
        """Returns (attempts, correct) over all spelling questions."""
        row = self._conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(correct), 0) FROM questions"
            " WHERE level = 'spell' AND correct IS NOT NULL"
        ).fetchone()
        return row[0], row[1]

    def written_score_total(self) -> int:
        return self._conn.execute(
            "SELECT COALESCE(SUM(score), 0) FROM questions"
        ).fetchone()[0]

    def lesson_days(self) -> dict[date, bool]:
        """Maps each day with a lesson to whether it was completed."""
        return {
            date.fromisoformat(r["day"]): r["completed_at"] is not None
            for r in self._conn.execute(
                "SELECT day, completed_at FROM sessions WHERE kind = 'lesson'"
            )
        }

    def completed_lesson_days(self) -> set[date]:
        return {
            date.fromisoformat(r["day"])
            for r in self._conn.execute(
                "SELECT day FROM sessions"
                " WHERE kind = 'lesson' AND completed_at IS NOT NULL"
            )
        }

    def test_scores_at_grade(self, grade: int) -> list[float]:
        return [
            r["score_percent"]
            for r in self._conn.execute(
                "SELECT score_percent FROM sessions WHERE kind = 'test'"
                " AND grade = ? AND score_percent IS NOT NULL ORDER BY day",
                (grade,),
            )
        ]

    def grade(self, default: int) -> int:
        row = self._conn.execute(
            "SELECT value FROM settings WHERE key = 'grade'"
        ).fetchone()
        return default if row is None else int(row["value"])

    def set_grade(self, grade: int) -> None:
        with self._conn:
            self._conn.execute(
                "INSERT INTO settings VALUES ('grade', ?)"
                " ON CONFLICT (key) DO UPDATE SET value = excluded.value",
                (str(grade),),
            )

    # Word Blitz

    def add_blitz_result(self, week: date, score: int, now: datetime) -> None:
        with self._conn:
            self._conn.execute(
                "INSERT INTO blitz_results (week, score, played_at) VALUES (?, ?, ?)",
                (week.isoformat(), score, now.isoformat()),
            )

    def blitz_best(self, week: date) -> int | None:
        return self._conn.execute(
            "SELECT MAX(score) FROM blitz_results WHERE week = ?", (week.isoformat(),)
        ).fetchone()[0]

    def blitz_best_total(self) -> int:
        """Sums each week's best score, so replaying can't farm points."""
        return self._conn.execute(
            "SELECT COALESCE(SUM(best), 0) FROM"
            " (SELECT MAX(score) AS best FROM blitz_results GROUP BY week)"
        ).fetchone()[0]

    # Reports

    def test_history(self) -> list[TestResult]:
        return [
            TestResult(date.fromisoformat(r["week"]), r["grade"], r["score_percent"])
            for r in self._conn.execute(
                "SELECT week, grade, score_percent FROM sessions"
                " WHERE kind = 'test' AND score_percent IS NOT NULL ORDER BY week"
            )
        ]

    def word_accuracy(self) -> list[WordAccuracy]:
        """Answered questions per word; story questions cover several words."""
        return [
            WordAccuracy(r["word"], r["attempts"], r["correct"])
            for r in self._conn.execute(
                "SELECT word, COUNT(*) AS attempts, SUM(correct) AS correct"
                " FROM questions WHERE level != 'create' AND correct IS NOT NULL"
                " GROUP BY word"
            )
        ]

    def written_answers(self, limit: int) -> list[WrittenAnswer]:
        return [
            WrittenAnswer(
                day=date.fromisoformat(r["day"]),
                kind=SessionKind(r["kind"]),
                level=Level(r["level"]),
                prompt=r["prompt"],
                response=r["response"],
                feedback=r["feedback"],
                score=r["score"],
            )
            for r in self._conn.execute(
                "SELECT day, kind, level, prompt, response, feedback, score"
                " FROM questions JOIN sessions ON sessions.id = session_id"
                f" WHERE level IN {_AI_GRADED_LEVELS} AND response IS NOT NULL"
                " ORDER BY day DESC, questions.position DESC LIMIT ?",
                (limit,),
            )
        ]


_AI_GRADED_LEVELS = "('evaluate', 'create')"
_LESSON_WORDS = (
    "SELECT word FROM session_words JOIN sessions ON sessions.id = session_id"
    " WHERE kind = 'lesson'"
)


def _to_stored_question(row: sqlite3.Row) -> StoredQuestion:
    question = Question(
        word=row["word"],
        level=Level(row["level"]),
        prompt=row["prompt"],
        options=tuple(json.loads(row["options"])),
        answer=row["answer"],
        rubric=row["rubric"],
    )
    correct = None if row["correct"] is None else bool(row["correct"])
    return StoredQuestion(
        id=row["id"],
        session_id=row["session_id"],
        question=question,
        chosen=row["chosen"],
        response=row["response"],
        feedback=row["feedback"],
        score=row["score"],
        correct=correct,
        retry_chosen=row["retry_chosen"],
        retry_response=row["retry_response"],
        retry_feedback=row["retry_feedback"],
        retry_score=row["retry_score"],
        retry_correct=None
        if row["retry_correct"] is None
        else bool(row["retry_correct"]),
        example_answer=row["example_answer"],
    )
