"""Unified deterministic recovery orchestration service."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import uuid
from sqlalchemy import select
from sqlalchemy.orm import Session

from recoverflow.db.models import PaymentCase, PaymentEvent
from recoverflow.services.audit_service import append_audit_entry
from recoverflow.services.channel_service import evaluate_channel_for_payment
from recoverflow.services.classifier import classify_failure
from recoverflow.services.timing_service import recommend_recovery_window


def process_failed_payment(
    db: Session,
    *,
    case_id: Optional[str],
    payment_id: Optional[str],
    order_id: str,
    customer_id: str,
    amount_paise: int,
    method: str,
    rail: str,
    error_reason: str,
    error_code: str = "BAD_REQUEST_ERROR",
    case_type: str = "payment",
    is_disputed: bool = False,
    comm_opt_out: bool = False,
    history: Optional[List[Dict[str, Any]]] = None,
    is_synthetic: bool = True,
) -> PaymentCase:
    """Validate, classify, check channel health, compute timing, and persist recovery plan."""
    resolved_case_id = case_id or f"rf_{uuid.uuid4().hex[:12]}"

    # Idempotent return if this case_id was already processed
    existing = db.execute(
        select(PaymentCase).where(PaymentCase.case_id == resolved_case_id)
    ).scalar_one_or_none()
    if existing is not None:
        return existing

    classification = classify_failure(
        error_reason=error_reason,
        amount_paise=amount_paise,
        case_type=case_type,
        is_disputed=is_disputed,
    )
    channel_eval = evaluate_channel_for_payment(db, method=method, rail=rail)
    now = datetime.now(timezone.utc)
    timing = recommend_recovery_window(
        created_at=now,
        failure_category=classification.category,
        method=method,
        attempt=1,
        history=history,
        comm_opt_out=comm_opt_out,
    )

    needs_review = classification.human_review_required
    review_reason = None
    if is_disputed:
        review_reason = "Customer disputed transaction; automated outreach halted."
    elif classification.confidence < 0.80:
        review_reason = f"Low classification confidence ({classification.confidence:.0%})."
    elif amount_paise > 5_000_000:
        review_reason = "High-value transaction exceeds ₹50,000 review threshold."
    elif case_type == "mandate" and amount_paise > 1_500_000:
        review_reason = "E-mandate amount exceeds ₹15,000 AFA ceiling."

    if comm_opt_out:
        status = "opted_out"
        recovery_method = "none"
        recommended_action = "suppress_outreach_opt_out"
    elif needs_review:
        status = "needs_review"
        recovery_method = "manual"
        recommended_action = classification.recommended_action
    elif not classification.retry_eligible:
        status = "closed"
        recovery_method = "payment_link"
        recommended_action = classification.recommended_action
    elif not channel_eval["healthy"]:
        status = "retrying"
        recovery_method = "payment_link"
        recommended_action = f"failover_to_{channel_eval['fallback_rail']}"
    else:
        status = "retrying"
        recovery_method = "auto_retry"
        recommended_action = classification.recommended_action

    max_retries = 0 if not classification.retry_eligible else 3

    case = PaymentCase(
        case_id=resolved_case_id,
        case_type=case_type,
        payment_id=payment_id,
        order_id=order_id,
        customer_id=customer_id,
        amount_paise=amount_paise,
        currency="INR",
        method=method,
        rail=rail,
        error_reason=error_reason,
        error_code=error_code,
        decline_class=classification.decline_class,
        failure_category=classification.category,
        classification_confidence=classification.confidence,
        classification_reason=classification.reason,
        retry_eligible=classification.retry_eligible,
        recommended_action=recommended_action,
        timing_explanation=timing["explanation"],
        status=status,
        recovery_method=recovery_method,
        recovered_amount_paise=0,
        retry_count=0,
        max_retries=max_retries,
        needs_review=needs_review,
        review_reason=review_reason,
        is_synthetic=is_synthetic,
    )
    db.add(case)
    db.flush()

    db.add(
        PaymentEvent(
            event_id=f"evt_{uuid.uuid4().hex[:16]}",
            idempotency_key=f"process:{resolved_case_id}",
            case_id=resolved_case_id,
            event_type="payment_failed_processed",
            source="recovery_orchestrator",
            payload_json="{}",
            processing_status="processed",
        )
    )

    append_audit_entry(
        db,
        case_id=resolved_case_id,
        actor="recovery_engine",
        action="recovery_planned",
        rule_fired=f"{classification.category}_{status}",
        reason=classification.reason,
        details={
            "category": classification.category,
            "confidence": classification.confidence,
            "retry_eligible": classification.retry_eligible,
            "channel_healthy": channel_eval["healthy"],
            "recommended_action": recommended_action,
            "needs_review": needs_review,
        },
    )
    db.commit()
    db.refresh(case)
    return case

