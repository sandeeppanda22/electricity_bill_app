"""API tests.

The save/list/delete tests write to a real database. The live Neon URL is committed in .env,
so they only run when you ask for it:  RUN_DB_TESTS=1 ./build.sh test
All saved test data uses year 1999 and is deleted before and after each test.
"""
import os

import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.test_calc import OCT_2026

client = TestClient(app)  # not used as a context manager, so the startup table step doesn't run
needs_db = pytest.mark.skipif(os.environ.get("RUN_DB_TESTS") != "1", reason="set RUN_DB_TESTS=1 to run")
TEST_MONTHS = ["1999-01", "1999-02"]


@pytest.fixture
def clean_db():
    from app import db

    def wipe():
        with db.connect() as conn:
            conn.execute("DELETE FROM bill WHERE to_char(bill_month,'YYYY') = '1999'")

    wipe()
    yield
    wipe()


def test_home_page_loads():
    res = client.get("/")
    assert res.status_code == 200
    assert "Electricity Bill Splitter" in res.text


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_calculate_endpoint():
    res = client.post("/api/calculate", json=OCT_2026)
    assert res.status_code == 200
    body = res.json()
    assert [u["total_amount"] for u in body["users"]] == ["3256", "1048", "1030"]


def test_calculate_rejects_bad_reading():
    bad = {**OCT_2026, "users": [{"name": "X", "prev_reading": 10, "curr_reading": 5}]}
    res = client.post("/api/calculate", json=bad)
    assert res.status_code == 422
    assert "lower than previous" in res.text


@needs_db
def test_save_list_open_delete(clean_db):
    bill_id = client.post("/api/bills", json={**OCT_2026, "bill_month": TEST_MONTHS[0]}).json()["id"]

    listed = [b for b in client.get("/api/bills").json() if b["id"] == bill_id]
    assert listed and listed[0]["bill_month"] == "1999-01" and listed[0]["user_count"] == 3

    bill = client.get(f"/api/bills/{bill_id}").json()
    assert [u["name"] for u in bill["users"]] == ["Sandeep", "Sourav", "Somun"]
    assert [float(u["total_amount"]) for u in bill["users"]] == [3256, 1048, 1030]

    assert client.delete(f"/api/bills/{bill_id}").status_code == 200
    assert client.get(f"/api/bills/{bill_id}").status_code == 404


@needs_db
def test_saving_same_month_replaces_it(clean_db):
    month = {**OCT_2026, "bill_month": TEST_MONTHS[1]}
    first = client.post("/api/bills", json=month).json()["id"]
    second = client.post("/api/bills", json={**month, "total_amount": 6000}).json()["id"]
    assert client.get(f"/api/bills/{first}").status_code == 404
    assert float(client.get(f"/api/bills/{second}").json()["total_amount"]) == 6000


@needs_db
def test_history_lists_months_with_their_users(clean_db):
    client.post("/api/bills", json={**OCT_2026, "bill_month": TEST_MONTHS[0]})
    client.post("/api/bills", json={**OCT_2026, "bill_month": TEST_MONTHS[1]})

    mine = [b for b in client.get("/api/history").json() if b["month"] in TEST_MONTHS]
    assert [b["month"] for b in mine] == ["1999-02", "1999-01"]  # newest first
    for b in mine:
        assert [u["name"] for u in b["users"]] == ["Sandeep", "Sourav", "Somun"]
        assert [float(u["total_amount"]) for u in b["users"]] == [3256, 1048, 1030]
        assert b["saved_on"]


@needs_db
def test_delete_missing_bill_returns_404():
    assert client.delete("/api/bills/999999999").status_code == 404
