"""Append-only SHA-256 hash-chained audit ledger service."""

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from recoverflow.db.models import AuditEntry

GENESIS_HASH = "0" * 64


def compute_entry_hash(
    *,
    seq_no: int,
    prev_hash: str,
    case_id: str,
    actor: str,
    action: str,
    rule_fired: str,
    reason: str,
    details_json: str,
    created_at_iso: str,
) -> str:
    """Compute canonical SHA-256 over every security-relevant field."""
    payload = {
        "seq_no": seq_no,
        "prev_hash": prev_hash,
        "case_id": case_id,
        "actor": actor,
        "action": action,
        "rule_fired": rule_fired,
        "reason": reason,
        "details_json": details_json,
        "created_at": created_at_iso,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _normalize_ts(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def append_audit_entry(
    db: Session,
    *,
    case_id: str,
    actor: str,
    action: str,
    rule_fired: str,
    reason: str,
    details: Optional[Dict[str, Any]] = None,
) -> AuditEntry:
    """Append a single tamper-evident record to the audit ledger."""
    last = db.execute(
        select(AuditEntry).order_by(AuditEntry.seq_no.desc()).limit(1)
    ).scalar_one_or_none()

    next_seq = (last.seq_no + 1) if last else 1
    prev_hash = last.canonical_hash if last else GENESIS_HASH
    created_at = datetime.now(timezone.utc)
    details_json = json.dumps(details or {}, sort_keys=True, default=str)

    canonical_hash = compute_entry_hash(
        seq_no=next_seq,
        prev_hash=prev_hash,
        case_id=case_id,
        actor=actor,
        action=action,
        rule_fired=rule_fired,
        reason=reason,
        details_json=details_json,
        created_at_iso=_normalize_ts(created_at),
    )

    entry = AuditEntry(
        seq_no=next_seq,
        case_id=case_id,
        actor=actor,
        action=action,
        rule_fired=rule_fired,
        reason=reason,
        details_json=details_json,
        prev_hash=prev_hash,
        canonical_hash=canonical_hash,
        created_at=created_at,
    )
    db.add(entry)
    db.flush()
    return entry


def verify_ledger_integrity(db: Session) -> Dict[str, Any]:
    """Verify sequence continuity, hash linkage, and full-payload SHA-256 hashes."""
    entries: List[AuditEntry] = list(
        db.execute(select(AuditEntry).order_by(AuditEntry.seq_no.asc())).scalars().all()
    )
    expected_prev = GENESIS_HASH
    expected_seq = 1

    for entry in entries:
        if entry.seq_no != expected_seq:
            return {
                "valid": False,
                "total_records": len(entries),
                "broken_seq_no": entry.seq_no,
                "message": f"Sequence gap at seq_no={entry.seq_no}, expected {expected_seq}",
            }
        if entry.prev_hash != expected_prev:
            return {
                "valid": False,
                "total_records": len(entries),
                "broken_seq_no": entry.seq_no,
                "message": f"Broken prev_hash link at seq_no={entry.seq_no}",
            }
        recomputed = compute_entry_hash(
            seq_no=entry.seq_no,
            prev_hash=entry.prev_hash,
            case_id=entry.case_id,
            actor=entry.actor,
            action=entry.action,
            rule_fired=entry.rule_fired,
            reason=entry.reason,
            details_json=entry.details_json,
            created_at_iso=_normalize_ts(entry.created_at),
        )
        if entry.canonical_hash != recomputed:
            return {
                "valid": False,
                "total_records": len(entries),
                "broken_seq_no": entry.seq_no,
                "message": f"Payload hash mismatch at seq_no={entry.seq_no}",
            }
        expected_prev = entry.canonical_hash
        expected_seq += 1

    return {
        "valid": True,
        "total_records": len(entries),
        "broken_seq_no": None,
        "latest_hash": expected_prev,
        "message": f"Verified {len(entries)} audit records",
    }


def list_audit_entries(db: Session, *, case_id: Optional[str] = None, limit: int = 100) -> List[AuditEntry]:
    stmt = select(AuditEntry).order_by(AuditEntry.seq_no.desc()).limit(limit)
    if case_id:
        stmt = (
            select(AuditEntry)
            .where(AuditEntry.case_id == case_id)
            .order_by(AuditEntry.seq_no.desc())
            .limit(limit)
        )
    return list(db.execute(stmt).scalars().all())

