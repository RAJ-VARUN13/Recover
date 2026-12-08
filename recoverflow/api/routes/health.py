"""Liveness, readiness, and system metadata endpoints."""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from recoverflow.core.config import Settings, get_settings
from recoverflow.db.session import get_db
from recoverflow.schemas.health import HealthResponse, ReadinessResponse, SystemInfoResponse
from recoverflow.services.health_service import build_readiness_report

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def liveness(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Lightweight liveness probe."""
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
    )


@router.get("/health/ready", response_model=ReadinessResponse)
def readiness(
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ReadinessResponse:
    """Readiness probe verifying database connectivity and configured integrations."""
    report = build_readiness_report(db=db, settings=settings)
    if report.status != "ready":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return report


@router.get("/api/v1/system/info", response_model=SystemInfoResponse)
def system_info(settings: Settings = Depends(get_settings)) -> SystemInfoResponse:
    """Return RecoverFlow identity, runtime mode, and original attribution."""
    return SystemInfoResponse(
        product=settings.app_name,
        tagline=settings.app_tagline,
        version=settings.app_version,
        environment=settings.app_env,
        database_dialect=settings.database_dialect,
        outbound_comms_enabled=settings.enable_outbound_comms,
        data_mode=settings.synthetic_mode_label,
        attribution="Evolved independently from meerpi/Razorpay_hackathon",
    )

