"""Hash-chained audit ledger query, verification, and export routes."""

from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from recoverflow.db.session import get_db
from recoverflow.schemas.phase3 import AuditEntryRead
from recoverflow.services.audit_service import list_audit_entries, verify_ledger_integrity

router = APIRouter(prefix="/api/v1/audit", tags=["audit"])


@router.get("", response_model=List[AuditEntryRead])
def get_audit_entries(
    case_id: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> List[AuditEntryRead]:
    entries = list_audit_entries(db, case_id=case_id, limit=limit)
    return [AuditEntryRead.model_validate(e) for e in entries]


@router.get("/verify")
def verify_audit_ledger(db: Session = Depends(get_db)):
    return verify_ledger_integrity(db)


@router.get("/export")
def export_audit_ledger(db: Session = Depends(get_db)):
    entries = list_audit_entries(db, limit=1000)
    return {
        "integrity": verify_ledger_integrity(db),
        "records": [AuditEntryRead.model_validate(e).model_dump() for e in reversed(entries)],
    }

