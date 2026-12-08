"""Repository layer for PaymentCase database operations."""

from typing import List, Optional, Tuple
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from recoverflow.db.models import PaymentCase


class CaseRepository:
    """Encapsulates SQLAlchemy queries for PaymentCase."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_cases(
        self,
        *,
        page: int = 1,
        limit: int = 50,
        status: Optional[str] = None,
        case_type: Optional[str] = None,
        decline_class: Optional[str] = None,
    ) -> Tuple[List[PaymentCase], int]:
        filters = []
        if status:
            filters.append(PaymentCase.status == status)
        if case_type:
            filters.append(PaymentCase.case_type == case_type)
        if decline_class:
            filters.append(PaymentCase.decline_class == decline_class)

        count_stmt = select(func.count()).select_from(PaymentCase).where(*filters)
        total = int(self.db.execute(count_stmt).scalar_one())

        stmt = (
            select(PaymentCase)
            .where(*filters)
            .order_by(PaymentCase.needs_review.desc(), PaymentCase.created_at.desc())
            .offset((page - 1) * limit)
            .limit(limit)
        )
        items = list(self.db.execute(stmt).scalars().all())
        return items, total

    def get_by_case_id(self, case_id: str) -> Optional[PaymentCase]:
        stmt = select(PaymentCase).where(PaymentCase.case_id == case_id)
        return self.db.execute(stmt).scalar_one_or_none()

