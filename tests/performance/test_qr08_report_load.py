"""QR-08: a monthly report over 10,000 expenses finishes within 10 s in the background,
and API latency while it runs stays within 20% of the baseline. Owner: Waleed Tariq.

Run: pytest -m performance -s

The duration part passes. The latency part did not meet +20% in 10 of 10 measured runs on
a 2-core laptop (report and API share one Python process and its GIL): it is defect
DEF-13, kept visible here as an expected failure until its corrective action is done.
"""

import statistics
import threading
import time

import pytest
from fastapi.testclient import TestClient

from hisaab.api.app import create_app
from hisaab.domain.models import JobStatus
from tests.performance.conftest import seed_expenses

pytestmark = pytest.mark.performance


def run_report(t):
    """Seed 10,000 expenses, run one report and sample GET /balances before and during it."""
    seed_expenses(t.c, t.group_id, t.ali, [t.sara, t.bilal], 10_000)
    headers = {"X-User-Id": str(t.ali)}
    url = f"/groups/{t.group_id}/balances"
    with TestClient(create_app(t.c)) as client:
        before = []
        for _ in range(60):
            begin = time.perf_counter()
            assert client.get(url, headers=headers).status_code == 200
            before.append((time.perf_counter() - begin) * 1000)
        start = time.perf_counter()
        job = client.post(f"/groups/{t.group_id}/reports", headers=headers,
                          json={"period": "2026-11", "format": "csv"}).json()
        during, done = [], threading.Event()
        waiter = threading.Thread(target=lambda: (t.c.worker.wait(job["id"], 30), done.set()))
        waiter.start()
        while not done.is_set():  # individual samples, taken only while the job runs
            begin = time.perf_counter()
            assert client.get(url, headers=headers).status_code == 200
            if not done.is_set():
                during.append((time.perf_counter() - begin) * 1000)
        waiter.join()
        elapsed = time.perf_counter() - start
        status = client.get(f"/reports/{job['id']}", headers=headers).json()["status"]
    return elapsed, status, statistics.median(before), during


def test_qr08_report_of_10000_expenses_finishes_within_10_s(perf_trip):
    elapsed, status, _before, _during = run_report(perf_trip)
    print(f"\nQR-08 duration: report of 10,000 expenses took {elapsed:.2f} s (target 10 s)")
    assert status == JobStatus.DONE.value
    assert elapsed <= 10


@pytest.mark.xfail(reason="DEF-13: in-process report thread slows API calls by more than 20%",
                   strict=False)
def test_qr08_api_latency_during_report_within_20_percent(perf_trip):
    _elapsed, _status, before, during = run_report(perf_trip)
    ratio = statistics.median(during) / before
    print(f"\nQR-08 latency: GET /balances median {before:.1f} ms before, "
          f"{statistics.median(during):.1f} ms during over {len(during)} calls "
          f"({(ratio - 1) * 100:+.0f}%, target at most +20%)")
    assert ratio <= 1.20
