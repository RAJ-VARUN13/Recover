"""Tests for database-backed /api/v1/cases endpoints."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from recoverflow.db.models import PaymentCase


def test_list_cases_pagination_and_filters(client: TestClient, db_session: Session) -> None:
    db_session.add_all([
        PaymentCase(
            case_id="case_a",
            case_type="payment",
            order_id="ord_a",
            customer_id="cust_a",
            amount_paise=100000,
            decline_class="soft",
            status="open",
            needs_review=False,
        ),
        PaymentCase(
            case_id="case_b",
            case_type="mandate",
            order_id="ord_b",
            customer_id="cust_b",
            amount_paise=2500000,
            decline_class="hard",
            status="needs_review",
            needs_review=True,
        ),
    ])
    db_session.commit()

    res = client.get("/api/v1/cases?page=1&limit=10")
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 2
    # needs_review=True sorts first
    assert body["items"][0]["case_id"] == "case_b"

    filtered = client.get("/api/v1/cases?case_type=mandate&decline_class=hard")
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["case_id"] == "case_b"


def test_get_single_case(client: TestClient, db_session: Session) -> None:
    db_session.add(
        PaymentCase(
            case_id="case_single_1",
            order_id="ord_1",
            customer_id="cust_1",
            amount_paise=50000,
        )
    )
    db_session.commit()

    res = client.get("/api/v1/cases/case_single_1")
    assert res.status_code == 200
    assert res.json()["amount_paise"] == 50000

