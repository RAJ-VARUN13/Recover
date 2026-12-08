"""Phase 3 schema extensions: classification, HITL overrides, circuit breaker, reconciliation.

Revision ID: 0002_phase3_tables
Revises: 0001_initial_schema
Create Date: 2026-12-08
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0002_phase3_tables"
down_revision: Union[str, Sequence[str], None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("payment_cases") as batch_op:
        batch_op.add_column(sa.Column("rail", sa.String(length=32), nullable=False, server_default="HDFC"))
        batch_op.add_column(sa.Column("failure_category", sa.String(length=48), nullable=False, server_default="soft_decline"))
        batch_op.add_column(sa.Column("classification_confidence", sa.Float(), nullable=False, server_default="0.85"))
        batch_op.add_column(sa.Column("classification_reason", sa.Text(), nullable=False, server_default=""))
        batch_op.add_column(sa.Column("retry_eligible", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch_op.add_column(sa.Column("recommended_action", sa.String(length=128), nullable=False, server_default="schedule_retry"))
        batch_op.add_column(sa.Column("timing_explanation", sa.Text(), nullable=False, server_default=""))
        batch_op.add_column(sa.Column("max_retries", sa.Integer(), nullable=False, server_default="3"))
        batch_op.add_column(sa.Column("review_reason", sa.Text(), nullable=True))

    with op.batch_alter_table("channel_health") as batch_op:
        batch_op.add_column(sa.Column("circuit_state", sa.String(length=16), nullable=False, server_default="CLOSED"))
        batch_op.add_column(sa.Column("failure_streak", sa.Integer(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("fallback_rail", sa.String(length=64), nullable=True))

    op.create_table(
        "case_overrides",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("case_id", sa.String(length=64), nullable=False),
        sa.Column("operator", sa.String(length=64), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("override_action", sa.String(length=128), nullable=True),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["payment_cases.case_id"], name=op.f("fk_case_overrides_case_id_payment_cases"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_case_overrides")),
    )
    op.create_index(op.f("ix_case_overrides_case_id"), "case_overrides", ["case_id"], unique=False)

    op.create_table(
        "reconciliation_batches",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("batch_id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("total_records", sa.Integer(), nullable=False),
        sa.Column("matched_count", sa.Integer(), nullable=False),
        sa.Column("unmatched_count", sa.Integer(), nullable=False),
        sa.Column("duplicate_count", sa.Integer(), nullable=False),
        sa.Column("discrepancy_count", sa.Integer(), nullable=False),
        sa.Column("pending_settlement_count", sa.Integer(), nullable=False),
        sa.Column("rules_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reconciliation_batches")),
    )
    op.create_index(op.f("ix_reconciliation_batches_batch_id"), "reconciliation_batches", ["batch_id"], unique=True)

    op.create_table(
        "reconciliation_records",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("batch_id", sa.String(length=64), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("external_ref", sa.String(length=64), nullable=False),
        sa.Column("payment_id", sa.String(length=64), nullable=True),
        sa.Column("order_id", sa.String(length=64), nullable=True),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("record_status", sa.String(length=32), nullable=False),
        sa.Column("match_category", sa.String(length=48), nullable=False),
        sa.Column("matched_ref", sa.String(length=64), nullable=True),
        sa.Column("discrepancy_paise", sa.BigInteger(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("raw_json", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["batch_id"], ["reconciliation_batches.batch_id"], name=op.f("fk_reconciliation_records_batch_id_reconciliation_batches"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reconciliation_records")),
    )
    op.create_index(op.f("ix_reconciliation_records_batch_id"), "reconciliation_records", ["batch_id"], unique=False)
    op.create_index(op.f("ix_reconciliation_records_external_ref"), "reconciliation_records", ["external_ref"], unique=False)
    op.create_index(op.f("ix_reconciliation_records_match_category"), "reconciliation_records", ["match_category"], unique=False)
    op.create_index(op.f("ix_reconciliation_records_payment_id"), "reconciliation_records", ["payment_id"], unique=False)
    op.create_index(op.f("ix_reconciliation_records_source_type"), "reconciliation_records", ["source_type"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_reconciliation_records_source_type"), table_name="reconciliation_records")
    op.drop_index(op.f("ix_reconciliation_records_payment_id"), table_name="reconciliation_records")
    op.drop_index(op.f("ix_reconciliation_records_match_category"), table_name="reconciliation_records")
    op.drop_index(op.f("ix_reconciliation_records_external_ref"), table_name="reconciliation_records")
    op.drop_index(op.f("ix_reconciliation_records_batch_id"), table_name="reconciliation_records")
    op.drop_table("reconciliation_records")

    op.drop_index(op.f("ix_reconciliation_batches_batch_id"), table_name="reconciliation_batches")
    op.drop_table("reconciliation_batches")

    op.drop_index(op.f("ix_case_overrides_case_id"), table_name="case_overrides")
    op.drop_table("case_overrides")

    with op.batch_alter_table("channel_health") as batch_op:
        batch_op.drop_column("fallback_rail")
        batch_op.drop_column("failure_streak")
        batch_op.drop_column("circuit_state")

    with op.batch_alter_table("payment_cases") as batch_op:
        batch_op.drop_column("review_reason")
        batch_op.drop_column("max_retries")
        batch_op.drop_column("timing_explanation")
        batch_op.drop_column("recommended_action")
        batch_op.drop_column("retry_eligible")
        batch_op.drop_column("classification_reason")
        batch_op.drop_column("classification_confidence")
        batch_op.drop_column("failure_category")
        batch_op.drop_column("rail")

