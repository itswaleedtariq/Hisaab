"""DEF-06: an idempotency key already used in another group is a 409, never a 500.

Owner: Abdullah Rashid. These are fault-injection tests: the first one removes the
existence check, so the INSERT itself hits the UNIQUE constraint inside a unit of work.
"""

import threading

import pytest

from hisaab.domain.errors import ConflictError
from hisaab.domain.money import Money
from hisaab.expenses.service import NewExpense
from hisaab.persistence.sqlite import SqliteExpenseRepository


def second_group(trip):
    other = trip.c.groups.create_group("Office", trip.ali)
    trip.c.groups.add_member(other.id, trip.ali, trip.sara)
    return other.id


def post(trip, group_id, key):
    return trip.c.expenses.record(
        NewExpense(group_id, trip.ali, Money(1000), "equal", [trip.ali, trip.sara],
                   idempotency_key=key),
        trip.ali,
    )


def test_unique_violation_inside_a_unit_of_work_is_a_conflict(sqlite_trip, monkeypatch):
    other = second_group(sqlite_trip)
    post(sqlite_trip, sqlite_trip.group_id, "tap-7")
    # Fault: the existence check misses the stored key, as it would in a race.
    monkeypatch.setattr(SqliteExpenseRepository, "find_by_idempotency_key", lambda self, key: None)
    with pytest.raises(ConflictError):
        post(sqlite_trip, other, "tap-7")
    rows = sqlite_trip.c.database.query(
        "SELECT COUNT(*) AS n FROM expenses WHERE idempotency_key = ?", ("tap-7",))
    assert rows[0]["n"] == 1


def test_two_threads_two_groups_same_key(sqlite_trip):
    other = second_group(sqlite_trip)
    barrier, results = threading.Barrier(2), []

    def worker(group_id):
        barrier.wait()
        try:
            post(sqlite_trip, group_id, "tap-9")
            results.append("ok")
        except ConflictError:
            results.append("conflict")
        except Exception as exc:  # noqa: BLE001 - any other error is the defect
            results.append(type(exc).__name__)

    threads = [threading.Thread(target=worker, args=(g,)) for g in (sqlite_trip.group_id, other)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == ["conflict", "ok"]
