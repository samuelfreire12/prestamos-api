"""API tests against a real database that already has the synthetic data loaded.

They need the dbt tables too. They only read, so running them against Neon is safe.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_home_page(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Which states fall behind" in response.text


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_filters_by_state(client):
    rows = client.get("/loans", params={"state": "CA", "limit": 100}).json()
    assert rows
    assert {row["state"] for row in rows} == {"CA"}


def test_pages_do_not_repeat_loans(client):
    first = client.get("/loans", params={"limit": 10}).json()
    second = client.get("/loans", params={"limit": 10, "after_id": first[-1]["id"]}).json()
    assert len(first) == len(second) == 10
    assert second[0]["id"] > first[-1]["id"]


def test_loan_detail_is_consistent(client):
    loan = client.get("/loans/1").json()
    assert loan["id"] == 1
    assert loan["installments_paid"] + loan["installments_overdue"] <= loan["term_months"]
    assert (loan["installments_overdue"] > 0) == (loan["days_past_due"] > 0)


def test_missing_loan(client):
    assert client.get("/loans/999999").status_code == 404


@pytest.mark.parametrize("path", ["/loans?limit=5000", "/loans?state=california", "/loans/abc"])
def test_rejects_invalid_input(client, path):
    assert client.get(path).status_code == 422


def test_summary_covers_every_loan(client):
    rows = client.get("/summary").json()
    assert sum(row["loans"] for row in rows) == 500
    rates = [row["delinquency_rate"] for row in rows]
    assert rates == sorted(rates, reverse=True)
    assert all(0 < rate < 50 for rate in rates)
