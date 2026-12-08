"""Tests for Alembic migrations and SQLAlchemy ORM constraints."""

from pathlib import Path
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from recoverflow.db.models import AuditEntry, ChannelHealthState, PaymentCase, PaymentEvent


def test_alembic_upgrade_downgrade_cycle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_file = tmp_path / "migration_test.db"
    db_url = f"sqlite+pysqlite:///{db_file.as_posix()}"

    monkeypatch.setenv("DATABASE_URL", db_url)
    from recoverflow.core.config import get_settings

    get_settings.cache_clear()
    try:
        alembic_cfg = Config("alembic.ini")
        alembic_cfg.set_main_option("sqlalchemy.url", db_url)

        command.upgrade(alembic_cfg, "head")
        engine = create_engine(db_url)
        tables = set(inspect(engine).get_table_names())
        assert {"payment_cases", "payment_events", "audit_entries", "channel_health"}.issubset(tables)
        engine.dispose()

        command.downgrade(alembic_cfg, "base")
        engine2 = create_engine(db_url)
        tables_after_down = set(inspect(engine2).get_table_names())
        assert "payment_cases" not in tables_after_down
        engine2.dispose()

        command.upgrade(alembic_cfg, "head")
    finally:
        get_settings.cache_clear()


def test_payment_event_idempotency_unique_constraint(db_session: Session) -> None:
    case = PaymentCase(
        case_id="case_001",
        order_id="order_001",
        customer_id="cust_001",
        amount_paise=150000,
    )
    db_session.add(case)
    db_session.flush()

    evt1 = PaymentEvent(
        event_id="evt_1",
        idempotency_key="rzp_evt_abc123",
        case_id="case_001",
        event_type="payment.failed",
    )
    evt2 = PaymentEvent(
        event_id="evt_2",
        idempotency_key="rzp_evt_abc123",
        case_id="case_001",
        event_type="payment.failed",
    )
    db_session.add(evt1)
    db_session.commit()

    db_session.add(evt2)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_audit_entry_and_channel_health_persistence(db_session: Session) -> None:
    entry = AuditEntry(
        seq_no=1,
        case_id="case_001",
        actor="system",
        action="classify",
        rule_fired="soft_decline_classified",
        reason="Insufficient funds",
        prev_hash="0" * 64,
        canonical_hash="a" * 64,
    )
    channel = ChannelHealthState(
        rail_id="hdfc_netbanking",
        name="HDFC Bank Netbanking",
        method="netbanking",
        issuer="HDFC",
        is_simulated=True,
    )
    db_session.add_all([entry, channel])
    db_session.commit()

    assert db_session.query(AuditEntry).count() == 1
    assert db_session.query(ChannelHealthState).one().is_simulated is True

