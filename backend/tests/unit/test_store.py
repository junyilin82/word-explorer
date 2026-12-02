import sqlite3
from datetime import date
from pathlib import Path

from vocab.store import SessionKind, Store, migrate

_V1_SCHEMA = """
CREATE TABLE sessions (id INTEGER PRIMARY KEY, day TEXT NOT NULL UNIQUE,
    completed_at TEXT);
CREATE TABLE session_words (session_id INTEGER NOT NULL, position INTEGER NOT NULL,
    word TEXT NOT NULL, PRIMARY KEY (session_id, position));
CREATE TABLE questions (id INTEGER PRIMARY KEY, session_id INTEGER NOT NULL,
    position INTEGER NOT NULL, word TEXT NOT NULL, level TEXT NOT NULL,
    prompt TEXT NOT NULL, options TEXT NOT NULL, answer INTEGER, rubric TEXT,
    chosen INTEGER, response TEXT, feedback TEXT, score INTEGER, correct INTEGER);
INSERT INTO sessions VALUES (1, '2026-12-02', '2026-12-02T16:00:00');
INSERT INTO session_words VALUES (1, 0, 'reluctant');
INSERT INTO questions VALUES (1, 1, 0, 'reluctant', 'remember', 'p', '["a","b"]',
    0, NULL, 0, NULL, NULL, NULL, 1);
"""


def test_migrates_a_milestone_two_database(tmp_path: Path) -> None:
    conn = sqlite3.connect(tmp_path / "old.db")
    conn.executescript(_V1_SCHEMA)
    migrate(conn)

    store = Store(conn)
    lesson = store.get_lesson(date(2026, 12, 2))
    assert lesson is not None
    assert lesson.kind == SessionKind.LESSON
    assert lesson.week == date(2026, 11, 30)
    assert lesson.words == ["reluctant"]
    assert lesson.completed
    assert store.app_graded_correct_count() == 1
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 3


def test_migrate_is_idempotent(tmp_path: Path) -> None:
    conn = sqlite3.connect(tmp_path / "new.db")
    migrate(conn)
    migrate(conn)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 3


def test_grade_defaults_until_set(store: Store) -> None:
    assert store.grade(default=4) == 4
    store.set_grade(5)
    store.set_grade(6)
    assert store.grade(default=4) == 6


def test_word_accuracy_and_written_answers(store: Store) -> None:
    from vocab.questions import Level, Question

    questions = [
        Question("eager", Level.REMEMBER, "p1", ("a", "b"), 0),
        Question("eager", Level.EVALUATE, "p2", rubric="r"),
        Question("eager, calm", Level.CREATE, "p3", rubric="r"),
    ]
    session = store.create_session(
        SessionKind.LESSON,
        date(2026, 12, 2),
        date(2026, 11, 30),
        4,
        ["eager"],
        questions,
    )
    q1, q2, q3 = session.questions
    store.record_answer(q1.id, 1, False)
    store.record_response(q2.id, "yes because", "Nice!", 2, True)
    store.record_response(q3.id, "a story", "Fun!", 1, True)

    [accuracy] = store.word_accuracy()
    assert (accuracy.word, accuracy.attempts, accuracy.correct) == ("eager", 2, 1)

    answers = store.written_answers(limit=10)
    assert [a.prompt for a in answers] == ["p3", "p2"]
    assert answers[0].feedback == "Fun!"
    assert store.written_answers(limit=1)[0].prompt == "p3"
