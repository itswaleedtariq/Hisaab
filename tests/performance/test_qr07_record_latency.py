"""QR-07: 95th percentile of POST /groups/{id}/expenses at or below 200 ms with 1,000
existing expenses. Owner: Waleed Tariq. Run: pytest -m performance -s"""

import time

import pytest
from fastapi.testclient import TestClient

from hisaab.api.app import create_app
from tests.performance.conftest import p95, seed_expenses

pytestmark = pytest.mark.performance
TARGET_MS = 200


def test_qr07_record_expense_p95(perf_trip):
    t = perf_trip
    seed_expenses(t.c, t.group_id, t.ali, [t.sara, t.bilal], 1000)
    samples = []
    with TestClient(create_app(t.c)) as client:
        for i in range(200):
            start = time.perf_counter()
            r = client.post(f"/groups/{t.group_id}/expenses", headers={"X-User-Id": str(t.ali)},
                            json={"payer_id": t.ali, "amount": f"{100 + i}.00",
                                  "split_type": "equal",
                                  "participants": [t.ali, t.sara, t.bilal]})
            samples.append((time.perf_counter() - start) * 1000)
            assert r.status_code == 201
    result = p95(samples)
    print(f"\nQR-07: 200 posts over 1,000 existing expenses, p95 = {result:.1f} ms "
          f"(median {sorted(samples)[100]:.1f} ms, target {TARGET_MS} ms)")
    assert result <= TARGET_MS
