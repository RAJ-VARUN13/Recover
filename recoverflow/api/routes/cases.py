"""Database-backed payment cases read API (Phase 2 foundation)."""

from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from recoverflow.core.exceptions import ResourceNotFoundError
from recoverflow.db.session import get_db
from recoverflow.repositories.case_repository import CaseRepository
from recoverflow.schemas.cases import PaginatedCasesResponse, PaymentCaseRead

router = APIRouter(prefix="/api/v1/cases", tags=["cases"])


@router.get("", response_model=PaginatedCasesResponse)
def list_cases(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    status: Optional[str] = Query(default=None),
    case_type: Optional[str] = Query(default=None),
    decline_class: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> PaginatedCasesResponse:
    """List recovery cases stored in PostgreSQL/SQLAlchemy."""
    repo = CaseRepository(db)
    items, total = repo.list_cases(
        page=page,
        limit=limit,
        status=status,
        case_type=case_type,
        decline_class=decline_class,
    )
    return PaginatedCasesResponse(
        items=[PaymentCaseRead.model_validate(item) for item in items],
        total=total,
        page=page,
        limit=limit,
    )


@router.get("/{case_id}", response_model=PaymentCaseRead)
def get_case(case_id: str, db: Session = Depends(get_db)) -> PaymentCaseRead:
    """Fetch a single recovery case by case_id."""
    repo = CaseRepository(db)
    record = repo.get_by_case_id(case_id)
    if record is None:
        raise ResourceNotFoundError("PaymentCase", case_id)
    return PaymentCaseRead.model_validate(record)

