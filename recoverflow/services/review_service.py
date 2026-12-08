"""Human-in-the-loop (HITL) case review and audited override service."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from recoverflow.core.exceptions import RecoverFlowError, ResourceNotFoundError
from recoverflow.db.models import CaseOverride, PaymentCase
from recoverflow.services.audit_service import append_audit_entry


ALLOWED_REVIEW_ACTIONS = {"approve", "reject", "override"}


def submit_case_review(
    db: Session,
    *,
    case_id: str,
    operator: str,
    action: str,
    note: str,
    override_action: str | None = None,
) -> CaseOverride:
    """Record an operator review decision and append an immutable audit entry."""
    if action not in ALLOWED_REVIEW_ACTIONS:
        raise RecoverFlowError(
            f"Unsupported review action '{action}'",
            code="INVALID_REVIEW_ACTION",
            status_code=400,
        )
    if not note.strip():
        raise RecoverFlowError(
            "Operator rationale note is required",
            code="MISSING_REVIEW_NOTE",
            status_code=400,
        )

    case = db.execute(
        select(PaymentCase).where(PaymentCase.case_id == case_id)
    ).scalar_one_or_none()
    if case is None:
        raise ResourceNotFoundError("PaymentCase", case_id)

    override = CaseOverride(
        case_id=case.case_id,
        operator=operator.strip() or "operator",
        action=action,
        override_action=override_action,
        note=note.strip(),
    )
    db.add(override)

    case.needs_review = False
    if action == "approve":
        case.status = "retrying" if case.retry_eligible else "closed"
    elif action == "override":
        case.status = "retrying"
        case.recovery_method = "payment_link"
        if override_action:
            case.recommended_action = override_action[:128]
    elif action == "reject":
        case.status = "closed"
        case.recovery_method = "manual"

    append_audit_entry(
        db,
        case_id=case.case_id,
        actor=override.operator,
        action=f"hitl_{action}",
        rule_fired="operator_manual_review",
        reason=override.note,
        details={
            "override_action": override_action,
            "new_status": case.status,
            "recovery_method": case.recovery_method,
        },
    )
    db.commit()
    db.refresh(override)
    return override

