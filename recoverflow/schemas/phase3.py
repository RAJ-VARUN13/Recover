"""Pydantic schemas for Phase 3 endpoints (webhooks, recovery, channels, HITL, reconciliation, audit)."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class ProcessFailureRequest(BaseModel):
    case_id: Optional[str] = None
    payment_id: Optional[str] = None
    order_id: str = Field(min_length=1, max_length=64)
    customer_id: str = Field(min_length=1, max_length=64)
    amount_paise: int = Field(gt=0)
    method: str = "card"
    rail: str = "HDFC"
    error_reason: str = "insufficient_funds"
    error_code: str = "BAD_REQUEST_ERROR"
    case_type: str = "payment"
    is_disputed: bool = False
    comm_opt_out: bool = False
    is_synthetic: bool = True


class CaseReviewRequest(BaseModel):
    operator: str = Field(min_length=1, max_length=64)
    action: str = Field(pattern="^(approve|reject|override)$")
    note: str = Field(min_length=3, max_length=500)
    override_action: Optional[str] = Field(default=None, max_length=128)


class CaseOverrideRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    case_id: str
    operator: str
    action: str
    override_action: Optional[str] = None
    note: str
    created_at: datetime


class ChannelHealthRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    rail_id: str
    name: str
    method: str
    issuer: str
    status: str
    circuit_state: str
    is_degraded: bool
    is_simulated: bool
    current_sr: float
    baseline_sr: float
    avg_latency_ms: int
    failure_streak: int
    fallback_rail: Optional[str] = None
    root_cause: Optional[str] = None
    updated_at: datetime


class ChannelSimulationRequest(BaseModel):
    degraded: bool
    root_cause: Optional[str] = None


class AuditEntryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    seq_no: int
    case_id: str
    actor: str
    action: str
    rule_fired: str
    reason: str
    details_json: str
    prev_hash: str
    canonical_hash: str
    created_at: datetime


class ReconciliationRecordInput(BaseModel):
    source_type: str = Field(pattern="^(internal|gateway|settlement|bank_credit)$")
    external_ref: str = Field(min_length=1, max_length=64)
    payment_id: Optional[str] = None
    order_id: Optional[str] = None
    amount_paise: int = Field(ge=0)
    currency: str = "INR"
    record_status: str = "settled"
    settled_at: Optional[str] = None


class ReconciliationBatchCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    records: Optional[List[ReconciliationRecordInput]] = None
    csv_content: Optional[str] = None
    amount_tolerance_paise: int = Field(default=0, ge=0)
    settlement_delay_hours: int = Field(default=48, ge=1)
    match_on_order_id: bool = True


class ReconciliationRecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    batch_id: str
    source_type: str
    external_ref: str
    payment_id: Optional[str] = None
    order_id: Optional[str] = None
    amount_paise: int
    currency: str
    record_status: str
    match_category: str
    matched_ref: Optional[str] = None
    discrepancy_paise: int
    explanation: str


class ReconciliationBatchRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    batch_id: str
    name: str
    status: str
    total_records: int
    matched_count: int
    unmatched_count: int
    duplicate_count: int
    discrepancy_count: int
    pending_settlement_count: int
    rules_json: str
    created_at: datetime


class ReconciliationBatchDetail(ReconciliationBatchRead):
    records: List[ReconciliationRecordRead] = Field(default_factory=list)


class VoiceSimulationRequest(BaseModel):
    scenario_name: str = "successful_recovery"
    case_id: str = "sim-voice-1"
    customer_name: str = "Aarav Patel"
    phone: str = "+919876543210"
    amount_paise: int = Field(default=450000, gt=0)
    call_hour_ist: Optional[int] = Field(default=11, ge=0, le=23)

