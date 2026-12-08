"""SQLAlchemy ORM models for RecoverFlow."""

from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import BigInteger, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from recoverflow.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PaymentCase(Base):
    """Failed-payment recovery case tracked through the pipeline."""

    __tablename__ = "payment_cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    case_type: Mapped[str] = mapped_column(String(32), nullable=False, default="payment", index=True)
    payment_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    order_id: Mapped[str] = mapped_column(String(64), nullable=False)
    customer_id: Mapped[str] = mapped_column(String(64), nullable=False)
    amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="INR")
    method: Mapped[str] = mapped_column(String(32), nullable=False, default="card")
    rail: Mapped[str] = mapped_column(String(32), nullable=False, default="HDFC")
    error_reason: Mapped[str] = mapped_column(String(64), nullable=False, default="payment_failed")
    error_code: Mapped[str] = mapped_column(String(64), nullable=False, default="BAD_REQUEST_ERROR")
    decline_class: Mapped[str] = mapped_column(String(32), nullable=False, default="soft", index=True)

    failure_category: Mapped[str] = mapped_column(String(48), nullable=False, default="soft_decline")
    classification_confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.85)
    classification_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    retry_eligible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    recommended_action: Mapped[str] = mapped_column(String(128), nullable=False, default="schedule_retry")
    timing_explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")

    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open", index=True)
    recovery_method: Mapped[str] = mapped_column(String(32), nullable=False, default="none")
    recovered_amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    needs_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    review_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    events: Mapped[list["PaymentEvent"]] = relationship(back_populates="payment_case", cascade="all, delete-orphan")
    overrides: Mapped[list["CaseOverride"]] = relationship(back_populates="payment_case", cascade="all, delete-orphan")


class PaymentEvent(Base):
    """Idempotent payment and webhook event log."""

    __tablename__ = "payment_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    case_id: Mapped[Optional[str]] = mapped_column(
        String(64),
        ForeignKey("payment_cases.case_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="system")
    payload_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    processing_status: Mapped[str] = mapped_column(String(32), nullable=False, default="processed")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    payment_case: Mapped[Optional["PaymentCase"]] = relationship(back_populates="events")


class CaseOverride(Base):
    """Human-in-the-loop review decisions and manual overrides."""

    __tablename__ = "case_overrides"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("payment_cases.case_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    operator: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    override_action: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    note: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    payment_case: Mapped["PaymentCase"] = relationship(back_populates="overrides")


class AuditEntry(Base):
    """Append-only SHA-256 hash-chained audit record."""

    __tablename__ = "audit_entries"
    __table_args__ = (Index("ix_audit_entries_case_seq", "case_id", "seq_no"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    seq_no: Mapped[int] = mapped_column(Integer, unique=True, nullable=False)
    case_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    actor: Mapped[str] = mapped_column(String(64), nullable=False, default="system")
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    rule_fired: Mapped[str] = mapped_column(String(128), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    details_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    canonical_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class ChannelHealthState(Base):
    """Payment channel health, latency, and circuit-breaker state."""

    __tablename__ = "channel_health"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rail_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    method: Mapped[str] = mapped_column(String(32), nullable=False)
    issuer: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="HEALTHY")
    circuit_state: Mapped[str] = mapped_column(String(16), nullable=False, default="CLOSED")
    is_degraded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    current_sr: Mapped[float] = mapped_column(Float, nullable=False, default=90.0)
    baseline_sr: Mapped[float] = mapped_column(Float, nullable=False, default=90.0)
    avg_latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=1000)
    failure_streak: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    fallback_rail: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    root_cause: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class ReconciliationBatch(Base):
    """Batch run comparing internal, gateway, settlement, and bank-credit records."""

    __tablename__ = "reconciliation_batches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    batch_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="completed")
    total_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    matched_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unmatched_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    discrepancy_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pending_settlement_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rules_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    records: Mapped[list["ReconciliationRecord"]] = relationship(back_populates="batch", cascade="all, delete-orphan")


class ReconciliationRecord(Base):
    """Individual reconciliation line item and deterministic match outcome."""

    __tablename__ = "reconciliation_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    batch_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("reconciliation_batches.batch_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    external_ref: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    payment_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    order_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="INR")
    record_status: Mapped[str] = mapped_column(String(32), nullable=False, default="settled")
    match_category: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    matched_ref: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    discrepancy_paise: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    raw_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")

    batch: Mapped["ReconciliationBatch"] = relationship(back_populates="records")
