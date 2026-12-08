"""Tests for fail-closed webhook security, idempotency, and full-payload SHA-256 audit."""

import hashlib
import hmac
import json
import time
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from recoverflow.core.config import Settings
from recoverflow.db.models import AuditEntry, PaymentCase
from recoverflow.services.audit_service import verify_ledger_integrity


def _sign(body: bytes, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def test_webhook_rejects_missing_or_invalid_signature(client: TestClient) -> None:
    payload = json.dumps({"event": "payment.captured", "created_at": int(time.time())}).encode()
    res = client.post("/api/v1/webhooks/razorpay", content=payload, headers={"X-Razorpay-Signature": "bad"})
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "INVALID_WEBHOOK_SIGNATURE"


def test_webhook_idempotency_and_replay_protection(
    db_session: Session,
    test_settings: Settings,
) -> None:
    from recoverflow.db.session import get_db
    from recoverflow.core.config import get_settings
    from recoverflow.main import create_app

    secret = "whsec_test_secret_123"
    sec_settings = test_settings.model_copy(update={"razorpay_webhook_secret": secret})
    app = create_app(settings=sec_settings)
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_settings] = lambda: sec_settings

    db_session.add(
        PaymentCase(
            case_id="case_wh_1",
            order_id="ord_wh_1",
            customer_id="cust_wh_1",
            amount_paise=75000,
            status="retrying",
        )
    )
    db_session.commit()

    with TestClient(app) as tc:
        # 1. Stale timestamp rejected
        stale_body = json.dumps({"event": "payment.captured", "created_at": int(time.time()) - 900}).encode()
        stale_res = tc.post(
            "/api/v1/webhooks/razorpay",
            content=stale_body,
            headers={"X-Razorpay-Signature": _sign(stale_body, secret)},
        )
        assert stale_res.status_code == 400
        assert stale_res.json()["error"]["code"] == "WEBHOOK_REPLAY_EXPIRED"

        # 2. Valid webhook processed once
        valid_body = json.dumps({
            "event": "payment.captured",
            "created_at": int(time.time()),
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_wh_001",
                        "amount": 75000,
                        "notes": {"case_id": "case_wh_1"},
                    }
                }
            },
        }).encode()
        headers = {
            "X-Razorpay-Signature": _sign(valid_body, secret),
            "X-Razorpay-Event-Id": "evt_unique_001",
        }
        r1 = tc.post("/api/v1/webhooks/razorpay", content=valid_body, headers=headers)
        assert r1.status_code == 200
        assert r1.json()["status"] == "processed"

        # 3. Duplicate delivery ignored
        r2 = tc.post("/api/v1/webhooks/razorpay", content=valid_body, headers=headers)
        assert r2.status_code == 200
        assert r2.json()["status"] == "duplicate_ignored"

    case = db_session.query(PaymentCase).filter_by(case_id="case_wh_1").one()
    assert case.status == "recovered"
    assert case.recovered_amount_paise == 75000
    assert db_session.query(AuditEntry).count() == 1


def test_audit_detects_details_payload_tampering(client: TestClient, db_session: Session) -> None:
    res = client.post(
        "/api/v1/recovery/process",
        json={
            "case_id": "case_audit_tamper",
            "order_id": "ord_t",
            "customer_id": "cust_t",
            "amount_paise": 50000,
            "error_reason": "insufficient_funds",
        },
    )
    assert res.status_code == 200
    assert verify_ledger_integrity(db_session)["valid"] is True

    # Tamper only with details_json (amount/metadata), leaving action & reason intact
    entry = db_session.query(AuditEntry).first()
    assert entry is not None
    entry.details_json = '{"tampered": true}'
    db_session.commit()

    check = verify_ledger_integrity(db_session)
    assert check["valid"] is False
    assert check["broken_seq_no"] == entry.seq_no

