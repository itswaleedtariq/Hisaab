"""DEF-09: a failing ROLLBACK must not hide the error that caused it. Owner: Abdullah Rashid.

Fault injection: the connection is wrapped so that ROLLBACK raises, as it would
after a disk or I/O failure.
"""

import sqlite3

import pytest

from hisaab.domain.errors import PersistenceError
from hisaab.persistence.sqlite import Database


class RollbackFails:
    def __init__(self, real):
        self.real = real

    def execute(self, sql, *args):
        if sql == "ROLLBACK":
            raise sqlite3.OperationalError("disk I/O error during rollback")
        return self.real.execute(sql, *args)


@pytest.fixture
def flaky(tmp_path):
    db = Database(tmp_path / "f.db")
    real = db.connection()
    db.connection = lambda: RollbackFails(real)  # type: ignore[method-assign]
    yield db
    db.__dict__.pop("connection", None)
    db.close()


def test_original_error_survives_a_failed_rollback(flaky):
    with pytest.raises(RuntimeError, match="original"), flaky.transaction():
        raise RuntimeError("original")


def test_database_error_keeps_its_own_cause(flaky):
    with pytest.raises(PersistenceError) as info, flaky.transaction() as conn:
        conn.execute("INSERT INTO users (name, email, created_at) VALUES (NULL, NULL, NULL)")
    assert isinstance(info.value.__cause__, sqlite3.IntegrityError)


def test_database_is_usable_after_a_failed_rollback(flaky):
    with pytest.raises(RuntimeError), flaky.transaction():
        raise RuntimeError("original")
    del flaky.connection  # the next caller gets a real, fresh connection
    assert flaky.query("SELECT COUNT(*) AS n FROM users")[0]["n"] == 0
