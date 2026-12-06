"""GET /reports/{id}/file (FR-14, FR-15) against SQLite. Owner: Waleed Tariq."""

import pytest
from fastapi.testclient import TestClient

from hisaab.api.app import create_app


@pytest.fixture
def client(sqlite_app):
    with TestClient(create_app(sqlite_app)) as c:
        yield c


def h(user_id):
    return {"X-User-Id": str(user_id)}


def make_report(client, fmt):
    ali = client.post("/users", json={"name": "Ali", "email": "ali@example.com"}).json()["id"]
    sara = client.post("/users", json={"name": "Sara", "email": "sara@example.com"}).json()["id"]
    gid = client.post("/groups", json={"name": "Flat 4B"}, headers=h(ali)).json()["id"]
    client.post(f"/groups/{gid}/members", json={"user_id": sara}, headers=h(ali))
    client.post(f"/groups/{gid}/expenses", headers=h(ali), json={
        "payer_id": ali, "amount": "300.00", "split_type": "equal", "participants": [ali, sara]})
    job = client.post(f"/groups/{gid}/reports", json={"period": "2026-11", "format": fmt},
                      headers=h(ali)).json()
    client.app.state.container.worker.wait(job["id"], timeout=5)
    return job["id"], ali, gid


def test_html_statement_downloads_as_an_attachment(client):
    job_id, ali, gid = make_report(client, "html")
    r = client.get(f"/reports/{job_id}/file", headers=h(ali))
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    assert r.headers["content-disposition"] == (
        f'attachment; filename="hisaab-group{gid}-2026-11.html"')
    assert "Total spent: 300.00 PKR" in r.text


def test_csv_downloads_with_csv_type(client):
    job_id, ali, _gid = make_report(client, "csv")
    r = client.get(f"/reports/{job_id}/file", headers=h(ali))
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert r.text.startswith("expense_id,spent_on")


def test_outsider_gets_403(client):
    job_id, _ali, _gid = make_report(client, "html")
    zara = client.post("/users", json={"name": "Zara", "email": "zara@example.com"}).json()["id"]
    assert client.get(f"/reports/{job_id}/file", headers=h(zara)).status_code == 403


def test_unknown_job_gets_404(client):
    make_report(client, "csv")
    assert client.get("/reports/999/file", headers=h(1)).status_code == 404
