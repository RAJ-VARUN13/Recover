"""Pydantic schemas for payment recovery cases."""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict


class PaymentCaseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    case_id: str
    case_type: str
    payment_id: Optional[str] = None
    order_id: str
    customer_id: str
    amount_paise: int
    currency: str
    method: str
    rail: str
    error_reason: str
    error_code: str
    decline_class: str
    failure_category: str
    classification_confidence: float
    classification_reason: str
    retry_eligible: bool
    recommended_action: str
    timing_explanation: str
    status: str
    recovery_method: str
    recovered_amount_paise: int
    retry_count: int
    max_retries: int
    needs_review: bool
    review_reason: Optional[str] = None
    is_synthetic: bool
    created_at: datetime
    updated_at: datetime


class PaginatedCasesResponse(BaseModel):
    success: bool = True
    items: List[PaymentCaseRead]
    total: int
    page: int
    limit: int
