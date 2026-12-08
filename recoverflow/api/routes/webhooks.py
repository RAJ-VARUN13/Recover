"""Webhook ingestion and event inspection routes."""

from typing import Optional
from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from recoverflow.core.config import Settings, get_settings
from recoverflow.db.models import PaymentEvent
from recoverflow.db.session import get_db
from recoverflow.services.webhook_service import ingest_razorpay_webhook

router = APIRouter(prefix="/api/v1/webhooks", tags=["webhooks"])


@router.post("/razorpay")
async def receive_razorpay_webhook(
    request: Request,
    x_razorpay_signature: str = Header(default=""),
    x_razorpay_event_id: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    raw_body = await request.body()
    return ingest_razorpay_webhook(
        db,
        raw_body=raw_body,
        signature=x_razorpay_signature,
        event_id_header=x_razorpay_event_id,
        settings=settings,
    )


@router.get("/events")
def list_webhook_events(limit: int = 50, db: Session = Depends(get_db)):
    events = list(
        db.execute(
            select(PaymentEvent).order_by(PaymentEvent.created_at.desc()).limit(min(limit, 200))
        ).scalars().all()
    )
    return {
        "success": True,
        "items": [
            {
                "event_id": e.event_id,
                "idempotency_key": e.idempotency_key,
                "case_id": e.case_id,
                "event_type": e.event_type,
                "source": e.source,
                "processing_status": e.processing_status,
                "created_at": e.created_at,
            }
            for e in events
        ],
    }

