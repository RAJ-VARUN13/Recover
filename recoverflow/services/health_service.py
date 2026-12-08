"""Health and dependency readiness checks for RecoverFlow."""

from sqlalchemy.orm import Session

from recoverflow.core.config import Settings
from recoverflow.db.session import check_database_health
from recoverflow.schemas.health import DependencyStatus, ReadinessResponse


def _check_redis(settings: Settings) -> DependencyStatus:
    if not settings.redis_url:
        return DependencyStatus(status="not_configured", detail="REDIS_URL not set; optional in Phase 2")
    try:
        import redis

        client = redis.Redis.from_url(settings.redis_url, socket_connect_timeout=1.5, socket_timeout=1.5)
        client.ping()
        return DependencyStatus(status="healthy", detail="PING succeeded")
    except Exception as exc:
        return DependencyStatus(status="degraded", detail=str(exc))


def build_readiness_report(db: Session, settings: Settings) -> ReadinessResponse:
    """Evaluate database, Redis, and Razorpay testbed readiness."""
    try:
        check_database_health(db)
        db_status = DependencyStatus(status="healthy", detail=f"dialect={settings.database_dialect}")
        overall = "ready"
    except Exception as exc:
        db_status = DependencyStatus(status="unhealthy", detail=str(exc))
        overall = "not_ready"

    redis_status = _check_redis(settings)
    rzp_status = (
        DependencyStatus(status="configured", detail="rzp_test_ mode")
        if settings.razorpay_testbed_configured
        else DependencyStatus(status="not_configured", detail="Mock/synthetic fallback active")
    )

    return ReadinessResponse(
        status=overall,
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        database=db_status,
        redis=redis_status,
        razorpay_testbed=rzp_status,
    )

