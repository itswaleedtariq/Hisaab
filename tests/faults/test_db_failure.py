"""QR-05 fault injection: a database failure in the middle of saving an expense.

Owner: Abdullah Rashid. The SQLite connection is wrapped so that one INSERT fails with
'database or disk is full', as a real full disk would. Expected: HTTP 500 with a generic
body, zero orphan rows, and the next request works normally.
"""

import sqlite3

import pytest
from fastapi.testclient import TestClient

from hisaab.api.app import create_app


class FailOn:
    """Delegates to the real connection but fails INSERTs into one table."""

    def __init__(self, real, table):
        self.real, self.table = real, table

    def execute(self, sql, *args):
        if sql.lstrip().upper().startswith(f"INSERT INTO {self.table.upper()}"):
            raise sqlite3.OperationalError("database or disk is full")
        return self.real.execute(sql, *args)

    def executemany(self, sql, *args):
        if sql.lstrip().upper().startswith(f"INSERT INTO {self.table.upper()}"):
            raise sqlite3.OperationalError("database or disk is full")
        return self.real.executemany(sql, *args)

    def __getattr__(self, name):
        return getattr(self.real, name)


def h(uid):
    return {"X-User-Id": str(uid)}


@pytest.fixture
def api(sqlite_app):
    with TestClient(create_app(sqlite_app)) as client:
        ids = [client.post("/users", json={"name": n, "email": f"{n}@example.com"}).json()["id"]
               for n in ("ali", "sara")]
        gid = client.post("/groups", json={"name": "Flat"}, headers=h(ids[0])).json()["id"]
        client.post(f"/groups/{gid}/members", json={"user_id": ids[1]}, headers=h(ids[0]))
        yield client, sqlite_app.database, gid, ids


def post(client, gid, payer):
    return client.post(f"/groups/{gid}/expenses", headers=h(payer),
                       json={"payer_id": payer, "amount": "500.00", "split_type": "equal",
                             "participants": [1, 2]})


def counts(db):
    return {t: db.query(f"SELECT COUNT(*) AS n FROM {t}")[0]["n"]  # noqa: S608 - fixed names
            for t in ("expenses", "expense_shares", "ledger_entries")}


@pytest.mark.parametrize("table", ["expense_shares", "ledger_entries"])
def test_qr05_failure_mid_save_leaves_no_partial_data(api, table, monkeypatch):
    client, db, gid, (ali, _sara) = api
    real = db.connection()
    monkeypatch.setattr(db, "connection", lambda: FailOn(real, table))
    r = post(client, gid, ali)
    assert r.status_code == 500
    assert "disk" not in r.text and "INSERT" not in r.text  # QR-10: nothing leaks
    monkeypatch.undo()
    assert counts(db) == {"expenses": 0, "expense_shares": 0, "ledger_entries": 0}
    assert post(client, gid, ali).status_code == 201  # the system recovers
    assert counts(db) == {"expenses": 1, "expense_shares": 2, "ledger_entries": 2}
