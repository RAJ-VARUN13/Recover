"""Tests for RecoverFlow configuration validation, health, and error handling."""

import pytest
from pydantic import ValidationError
from fastapi.testclient import TestClient

from recoverflow.core.config import Settings


def test_liveness_endpoint(client: TestClient) -> None:
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["service"] == "RecoverFlow"
    assert body["environment"] == "test"
    assert "X-Request-ID" in res.headers


def test_readiness_endpoint_verifies_database(client: TestClient) -> None:
    res = client.get("/health/ready")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ready"
    assert body["database"]["status"] == "healthy"
    assert body["redis"]["status"] == "not_configured"
    assert body["razorpay_testbed"]["status"] == "not_configured"


def test_system_info_preserves_attribution(client: TestClient) -> None:
    res = client.get("/api/v1/system/info")
    assert res.status_code == 200
    body = res.json()
    assert body["product"] == "RecoverFlow"
    assert body["outbound_comms_enabled"] is False
    assert "meerpi/Razorpay_hackathon" in body["attribution"]


def test_settings_reject_live_razorpay_keys() -> None:
    with pytest.raises(ValidationError):
        Settings(razorpay_key_id="rzp_live_should_fail")


def test_settings_reject_invalid_log_level() -> None:
    with pytest.raises(ValidationError):
        Settings(log_level="VERBOSE_INVALID")


def test_structured_404_error_shape(client: TestClient) -> None:
    res = client.get("/api/v1/cases/nonexistent-case-id")
    assert res.status_code == 404
    body = res.json()
    assert body["success"] is False
    assert body["error"]["code"] == "RESOURCE_NOT_FOUND"
    assert body["error"]["request_id"]

