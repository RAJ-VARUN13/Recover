"""Transaction reconciliation batch ingestion, reporting, and export routes."""

import csv
import io
from typing import List
from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from recoverflow.core.exceptions import RecoverFlowError
from recoverflow.db.session import get_db
from recoverflow.schemas.phase3 import (
    ReconciliationBatchCreateRequest,
    ReconciliationBatchDetail,
    ReconciliationBatchRead,
)
from recoverflow.services.reconciliation_service import (
    get_reconciliation_batch,
    list_reconciliation_batches,
    parse_reconciliation_csv,
    run_reconciliation_batch,
)

router = APIRouter(prefix="/api/v1/reconciliation", tags=["reconciliation"])


@router.post("/batches", response_model=ReconciliationBatchDetail)
def create_reconciliation_batch(
    payload: ReconciliationBatchCreateRequest,
    db: Session = Depends(get_db),
) -> ReconciliationBatchDetail:
    if payload.csv_content:
        records = parse_reconciliation_csv(payload.csv_content)
    elif payload.records:
        records = [r.model_dump() for r in payload.records]
    else:
        raise RecoverFlowError(
            "Provide either records or csv_content",
            code="MISSING_RECONCILIATION_INPUT",
            status_code=400,
        )

    batch = run_reconciliation_batch(
        db,
        name=payload.name,
        records=records,
        amount_tolerance_paise=payload.amount_tolerance_paise,
        settlement_delay_hours=payload.settlement_delay_hours,
        match_on_order_id=payload.match_on_order_id,
    )
    return ReconciliationBatchDetail.model_validate(batch)


@router.get("/batches", response_model=List[ReconciliationBatchRead])
def get_batches(limit: int = 50, db: Session = Depends(get_db)) -> List[ReconciliationBatchRead]:
    batches = list_reconciliation_batches(db, limit=min(limit, 200))
    return [ReconciliationBatchRead.model_validate(b) for b in batches]


@router.get("/batches/{batch_id}", response_model=ReconciliationBatchDetail)
def get_batch_detail(batch_id: str, db: Session = Depends(get_db)) -> ReconciliationBatchDetail:
    batch = get_reconciliation_batch(db, batch_id)
    return ReconciliationBatchDetail.model_validate(batch)


@router.get("/batches/{batch_id}/export")
def export_batch_csv(batch_id: str, db: Session = Depends(get_db)) -> Response:
    batch = get_reconciliation_batch(db, batch_id)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "source_type",
        "external_ref",
        "payment_id",
        "order_id",
        "amount_paise",
        "record_status",
        "match_category",
        "matched_ref",
        "discrepancy_paise",
        "explanation",
    ])
    for rec in batch.records:
        writer.writerow([
            rec.source_type,
            rec.external_ref,
            rec.payment_id or "",
            rec.order_id or "",
            rec.amount_paise,
            rec.record_status,
            rec.match_category,
            rec.matched_ref or "",
            rec.discrepancy_paise,
            rec.explanation,
        ])
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{batch.batch_id}.csv"'},
    )

