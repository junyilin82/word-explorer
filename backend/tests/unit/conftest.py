import sqlite3
from collections.abc import Iterator

import pytest

from vocab.debate_store import DebateStore
from vocab.store import Store, migrate


@pytest.fixture
def conn() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(":memory:")
    migrate(conn)
    yield conn
    conn.close()


@pytest.fixture
def store(conn: sqlite3.Connection) -> Store:
    return Store(conn)


@pytest.fixture
def debate_store(conn: sqlite3.Connection) -> DebateStore:
    return DebateStore(conn)
