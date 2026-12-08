"""Idempotent Razorpay webhook verification and lifecycle processing."""

import hashlib
import hmac
import json
import time
from typing import Any, Dict, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from recoverflow.core.config import Settings
from recoverflow.core.exceptions import RecoverFlowError
from recoverflow.db.models import PaymentCase, PaymentEvent
from recoverflow.services.audit_service import append_audit_entry


def verify_webhook_signature(raw_body: bytes, signature: str, secret: str) -> bool:
    """Fail-closed HMAC-SHA256 webhook signature check."""
    if not secret or not signature:
        return False
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature.strip())


def validate_replay_window(created_at_unix: Optional[int], max_age_seconds: int = 300) -> bool:
    """Reject stale webhook payloads outside the permitted replay window."""
    if created_at_unix is None:
        return True
    age = abs(int(time.time()) - int(created_at_unix))
    return age <= max_age_seconds


def ingest_razorpay_webhook(
    db: Session,
    *,
    raw_body: bytes,
    signature: str,
    event_id_header: Optional[str],
    settings: Settings,
    skip_replay_check: bool = False,
) -> Dict[str, Any]:
    """Verify signature, enforce idempotency, update case state, and append audit entry."""
    if not verify_webhook_signature(raw_body, signature, settings.razorpay_webhook_secret):
        raise RecoverFlowError(
            "Invalid or missing webhook signature",
            code="INVALID_WEBHOOK_SIGNATURE",
            status_code=401,
        )

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RecoverFlowError(
            "Malformed webhook JSON body",
            code="INVALID_WEBHOOK_PAYLOAD",
            status_code=400,
        ) from exc

    if not skip_replay_check and not validate_replay_window(payload.get("created_at")):
        raise RecoverFlowError(
            "Webhook timestamp outside replay window",
            code="WEBHOOK_REPLAY_EXPIRED",
            status_code=400,
        )

    event_name = payload.get("event", "unknown")
    payment_entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
    plink_entity = payload.get("payload", {}).get("payment_link", {}).get("entity", {})
    notes = payment_entity.get("notes") or plink_entity.get("notes") or {}

    payment_id = payment_entity.get("id")
    case_id = notes.get("case_id") or payload.get("case_id")
    idempotency_key = (
        event_id_header
        or payload.get("event_id")
        or f"{event_name}:{payment_id or plink_entity.get('id') or hashlib.sha256(raw_body).hexdigest()[:16]}"
    )

    existing = db.execute(
        select(PaymentEvent).where(PaymentEvent.idempotency_key == idempotency_key)
    ).scalar_one_or_none()
    if existing is not None:
        return {
            "status": "duplicate_ignored",
            "idempotency_key": idempotency_key,
            "event_type": event_name,
            "case_id": existing.case_id,
        }

    linked_case = None
    if case_id:
        linked_case = db.execute(
            select(PaymentCase).where(PaymentCase.case_id == case_id)
        ).scalar_one_or_none()

    evt = PaymentEvent(
        event_id=idempotency_key[:64],
        idempotency_key=idempotency_key,
        case_id=linked_case.case_id if linked_case else None,
        event_type=event_name,
        source="razorpay_webhook",
        payload_json=raw_body.decode("utf-8"),
        processing_status="processed",
    )
    db.add(evt)

    amount_paise = int(payment_entity.get("amount") or plink_entity.get("amount") or 0)
    if linked_case and event_name in ("payment.captured", "payment_link.paid", "order.paid"):
        linked_case.status = "recovered"
        linked_case.recovered_amount_paise = amount_paise or linked_case.amount_paise
        linked_case.recovery_method = "payment_link" if event_name == "payment_link.paid" else "webhook_capture"

    append_audit_entry(
        db,
        case_id=linked_case.case_id if linked_case else (case_id or "unmatched_webhook"),
        actor="razorpay_webhook",
        action="webhook_ingested",
        rule_fired=f"webhook_{event_name.replace('.', '_')}",
        reason=f"Verified and processed {event_name} (idempotency_key={idempotency_key}).",
        details={
            "event_name": event_name,
            "payment_id": payment_id,
            "amount_paise": amount_paise,
            "idempotency_key": idempotency_key,
        },
    )
    db.commit()

    return {
        "status": "processed",
        "idempotency_key": idempotency_key,
        "event_type": event_name,
        "case_id": linked_case.case_id if linked_case else case_id,
        "amount_paise": amount_paise,
    }

