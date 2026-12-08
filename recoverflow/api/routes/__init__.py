"""API route registrations."""

from fastapi import APIRouter

from recoverflow.api.routes.audit import router as audit_router
from recoverflow.api.routes.cases import router as cases_router
from recoverflow.api.routes.channels import router as channels_router
from recoverflow.api.routes.health import router as health_router
from recoverflow.api.routes.reconciliation import router as reconciliation_router
from recoverflow.api.routes.recovery import router as recovery_router
from recoverflow.api.routes.webhooks import router as webhooks_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(cases_router)
api_router.include_router(webhooks_router)
api_router.include_router(recovery_router)
api_router.include_router(channels_router)
api_router.include_router(audit_router)
api_router.include_router(reconciliation_router)
