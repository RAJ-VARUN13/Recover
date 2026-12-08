"""Tests for failure classification, recovery orchestration, channel circuit breaker, HITL, and voice sim."""

from fastapi.testclient import TestClient


def test_hard_decline_never_retries(client: TestClient) -> None:
    res = client.post(
        "/api/v1/recovery/process",
        json={
            "case_id": "case_hard_1",
            "order_id": "ord_h1",
            "customer_id": "cust_h1",
            "amount_paise": 25000,
            "error_reason": "card_expired",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["failure_category"] == "hard_decline"
    assert body["retry_eligible"] is False
    assert body["max_retries"] == 0
    assert body["status"] == "closed"


def test_disputed_and_high_value_require_human_review(client: TestClient) -> None:
    disputed = client.post(
        "/api/v1/recovery/process",
        json={
            "case_id": "case_disp_1",
            "order_id": "ord_d1",
            "customer_id": "cust_d1",
            "amount_paise": 10000,
            "error_reason": "insufficient_funds",
            "is_disputed": True,
        },
    )
    assert disputed.status_code == 200
    assert disputed.json()["needs_review"] is True
    assert disputed.json()["retry_eligible"] is False
    assert disputed.json()["status"] == "needs_review"

    review = client.post(
        "/api/v1/recovery/cases/case_disp_1/review",
        json={
            "operator": "varun_ops",
            "action": "override",
            "override_action": "send_upi_intent_link",
            "note": "Verified with customer on support ticket #441.",
        },
    )
    assert review.status_code == 200
    assert review.json()["operator"] == "varun_ops"

    updated = client.get("/api/v1/cases/case_disp_1").json()
    assert updated["needs_review"] is False
    assert updated["recommended_action"] == "send_upi_intent_link"


def test_channel_degradation_triggers_failover(client: TestClient) -> None:
    deg = client.post(
        "/api/v1/channels/hdfc_netbanking/simulate",
        json={"degraded": True, "root_cause": "Simulated CBS timeout"},
    )
    assert deg.status_code == 200
    assert deg.json()["circuit_state"] == "OPEN"

    res = client.post(
        "/api/v1/recovery/process",
        json={
            "case_id": "case_deg_1",
            "order_id": "ord_deg_1",
            "customer_id": "cust_deg_1",
            "amount_paise": 120000,
            "method": "netbanking",
            "rail": "HDFC",
            "error_reason": "bank_technical_error",
        },
    )
    assert res.status_code == 200
    assert res.json()["recommended_action"] == "failover_to_upi_intent"


def test_voice_simulation_enforces_rbi_calling_window(client: TestClient) -> None:
    night = client.post(
        "/api/v1/recovery/voice/simulate",
        json={"scenario_name": "successful_recovery", "call_hour_ist": 22},
    )
    assert night.status_code == 200
    assert night.json()["final_state"] == "CALL_FAILED"
    assert night.json()["sub_reason"] == "window_violation"

    day = client.post(
        "/api/v1/recovery/voice/simulate",
        json={"scenario_name": "successful_recovery", "call_hour_ist": 11},
    )
    assert day.status_code == 200
    assert day.json()["final_state"] == "CALL_COMPLETE"

