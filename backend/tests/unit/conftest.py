import sqlite3
from collections.abc import Iterator

import pytest

from vocab.store import Store, migrate


@pytest.fixture
def store() -> Iterator[Store]:
    conn = sqlite3.connect(":memory:")
    migrate(conn)
    yield Store(conn)
    conn.close()
