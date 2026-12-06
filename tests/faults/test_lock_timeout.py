"""Fault injection: a group stays locked longer than the timeout. Owner: Muhammad Abdullah.

Another thread holds group 1's lock (as a stuck request would). Expected: HTTP 503 with
Retry-After for group 1, no effect on group 2, and normal service once the lock is free.
"""

import threading

import pytest
from fastapi.testclient import TestClient

from hisaab.api.app import create_app
from hisaab.bootstrap import build_sqlite


def h(uid):
    return {"X-User-Id": str(uid)}


@pytest.fixture
def api(tmp_path, clock):
    container = build_sqlite(tmp_path / "t.db", clock=clock, lock_timeout_s=0.2)
    with TestClient(create_app(container)) as client:
        a = client.post("/users", json={"name": "Ali", "email": "ali@example.com"}).json()["id"]
        b = client.post("/users", json={"name": "Sara", "email": "sara@example.com"}).json()["id"]
        groups = []
        for name in ("Flat", "Trip"):
            gid = client.post("/groups", json={"name": name}, headers=h(a)).json()["id"]
            client.post(f"/groups/{gid}/members", json={"user_id": b}, headers=h(a))
            groups.append(gid)
        yield client, container, groups, a
    container.close()


def post(client, gid, payer):
    return client.post(f"/groups/{gid}/expenses", headers=h(payer),
                       json={"payer_id": payer, "amount": "90.00", "split_type": "equal",
                             "participants": [1, 2]})


def test_busy_group_gets_503_then_recovers(api):
    client, container, (flat, trip), ali = api
    held, release = threading.Event(), threading.Event()

    def stuck_request():
        with container.locks.hold(flat):
            held.set()
            release.wait(5)

    t = threading.Thread(target=stuck_request)
    t.start()
    held.wait(5)
    try:
        busy = post(client, flat, ali)
        assert busy.status_code == 503
        assert busy.headers["Retry-After"] == "1"
        assert busy.json()["error"] == "LockTimeoutError"
        assert post(client, trip, ali).status_code == 201  # other groups are not blocked
    finally:
        release.set()
        t.join()
    assert post(client, flat, ali).status_code == 201  # recovered
