"""Recovery orchestration, HITL review, and simulated voice FSM routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from recoverflow.core.config import Settings, get_settings
from recoverflow.db.session import get_db
from recoverflow.schemas.cases import PaymentCaseRead
from recoverflow.schemas.phase3 import (
    CaseOverrideRead,
    CaseReviewRequest,
    ProcessFailureRequest,
    VoiceSimulationRequest,
)
from recoverflow.services.recovery_service import process_failed_payment
from recoverflow.services.review_service import submit_case_review
from recoverflow.services.voice_service import run_simulated_voice_flow

router = APIRouter(prefix="/api/v1/recovery", tags=["recovery"])


@router.post("/process", response_model=PaymentCaseRead)
def process_failure(payload: ProcessFailureRequest, db: Session = Depends(get_db)) -> PaymentCaseRead:
    case = process_failed_payment(
        db,
        case_id=payload.case_id,
        payment_id=payload.payment_id,
        order_id=payload.order_id,
        customer_id=payload.customer_id,
        amount_paise=payload.amount_paise,
        method=payload.method,
        rail=payload.rail,
        error_reason=payload.error_reason,
        error_code=payload.error_code,
        case_type=payload.case_type,
        is_disputed=payload.is_disputed,
        comm_opt_out=payload.comm_opt_out,
        is_synthetic=payload.is_synthetic,
    )
    return PaymentCaseRead.model_validate(case)


@router.post("/cases/{case_id}/review", response_model=CaseOverrideRead)
def review_case(
    case_id: str,
    payload: CaseReviewRequest,
    db: Session = Depends(get_db),
) -> CaseOverrideRead:
    override = submit_case_review(
        db,
        case_id=case_id,
        operator=payload.operator,
        action=payload.action,
        note=payload.note,
        override_action=payload.override_action,
    )
    return CaseOverrideRead.model_validate(override)


@router.post("/voice/simulate")
def simulate_voice_call(
    payload: VoiceSimulationRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return run_simulated_voice_flow(
        db,
        scenario_name=payload.scenario_name,
        case_id=payload.case_id,
        customer_name=payload.customer_name,
        phone=payload.phone,
        amount_paise=payload.amount_paise,
        settings=settings,
        call_hour_ist=payload.call_hour_ist,
    )

