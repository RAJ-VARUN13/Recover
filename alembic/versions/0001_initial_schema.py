"""Initial RecoverFlow Phase 2 schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-08
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial_schema"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "payment_cases",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("case_id", sa.String(length=64), nullable=False),
        sa.Column("case_type", sa.String(length=32), nullable=False),
        sa.Column("payment_id", sa.String(length=64), nullable=True),
        sa.Column("order_id", sa.String(length=64), nullable=False),
        sa.Column("customer_id", sa.String(length=64), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("method", sa.String(length=32), nullable=False),
        sa.Column("error_reason", sa.String(length=64), nullable=False),
        sa.Column("error_code", sa.String(length=64), nullable=False),
        sa.Column("decline_class", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("recovery_method", sa.String(length=32), nullable=False),
        sa.Column("recovered_amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("retry_count", sa.Integer(), nullable=False),
        sa.Column("needs_review", sa.Boolean(), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_payment_cases")),
    )
    op.create_index(op.f("ix_payment_cases_case_id"), "payment_cases", ["case_id"], unique=True)
    op.create_index(op.f("ix_payment_cases_case_type"), "payment_cases", ["case_type"], unique=False)
    op.create_index(op.f("ix_payment_cases_decline_class"), "payment_cases", ["decline_class"], unique=False)
    op.create_index(op.f("ix_payment_cases_needs_review"), "payment_cases", ["needs_review"], unique=False)
    op.create_index(op.f("ix_payment_cases_payment_id"), "payment_cases", ["payment_id"], unique=False)
    op.create_index(op.f("ix_payment_cases_status"), "payment_cases", ["status"], unique=False)

    op.create_table(
        "payment_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("case_id", sa.String(length=64), nullable=True),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("processing_status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["payment_cases.case_id"], name=op.f("fk_payment_events_case_id_payment_cases"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_payment_events")),
        sa.UniqueConstraint("event_id", name=op.f("uq_payment_events_event_id")),
    )
    op.create_index(op.f("ix_payment_events_case_id"), "payment_events", ["case_id"], unique=False)
    op.create_index(op.f("ix_payment_events_event_type"), "payment_events", ["event_type"], unique=False)
    op.create_index(op.f("ix_payment_events_idempotency_key"), "payment_events", ["idempotency_key"], unique=True)

    op.create_table(
        "audit_entries",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("seq_no", sa.Integer(), nullable=False),
        sa.Column("case_id", sa.String(length=64), nullable=False),
        sa.Column("actor", sa.String(length=64), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("rule_fired", sa.String(length=128), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("details_json", sa.Text(), nullable=False),
        sa.Column("prev_hash", sa.String(length=64), nullable=False),
        sa.Column("canonical_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_entries")),
        sa.UniqueConstraint("canonical_hash", name=op.f("uq_audit_entries_canonical_hash")),
        sa.UniqueConstraint("seq_no", name=op.f("uq_audit_entries_seq_no")),
    )
    op.create_index(op.f("ix_audit_entries_case_id"), "audit_entries", ["case_id"], unique=False)
    op.create_index("ix_audit_entries_case_seq", "audit_entries", ["case_id", "seq_no"], unique=False)

    op.create_table(
        "channel_health",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("rail_id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("method", sa.String(length=32), nullable=False),
        sa.Column("issuer", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("is_degraded", sa.Boolean(), nullable=False),
        sa.Column("is_simulated", sa.Boolean(), nullable=False),
        sa.Column("current_sr", sa.Float(), nullable=False),
        sa.Column("baseline_sr", sa.Float(), nullable=False),
        sa.Column("avg_latency_ms", sa.Integer(), nullable=False),
        sa.Column("root_cause", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_channel_health")),
    )
    op.create_index(op.f("ix_channel_health_rail_id"), "channel_health", ["rail_id"], unique=True)


def downgrade() -> None:
    op.drop_index(op.f("ix_channel_health_rail_id"), table_name="channel_health")
    op.drop_table("channel_health")
    op.drop_index("ix_audit_entries_case_seq", table_name="audit_entries")
    op.drop_index(op.f("ix_audit_entries_case_id"), table_name="audit_entries")
    op.drop_table("audit_entries")
    op.drop_index(op.f("ix_payment_events_idempotency_key"), table_name="payment_events")
    op.drop_index(op.f("ix_payment_events_event_type"), table_name="payment_events")
    op.drop_index(op.f("ix_payment_events_case_id"), table_name="payment_events")
    op.drop_table("payment_events")
    op.drop_index(op.f("ix_payment_cases_status"), table_name="payment_cases")
    op.drop_index(op.f("ix_payment_cases_payment_id"), table_name="payment_cases")
    op.drop_index(op.f("ix_payment_cases_needs_review"), table_name="payment_cases")
    op.drop_index(op.f("ix_payment_cases_decline_class"), table_name="payment_cases")
    op.drop_index(op.f("ix_payment_cases_case_type"), table_name="payment_cases")
    op.drop_index(op.f("ix_payment_cases_case_id"), table_name="payment_cases")
    op.drop_table("payment_cases")

