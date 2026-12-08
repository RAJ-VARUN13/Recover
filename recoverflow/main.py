"""FastAPI application entrypoint for RecoverFlow."""

import logging
import time
import uuid
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from recoverflow.api.routes import api_router
from recoverflow.core.config import Settings, get_settings
from recoverflow.core.exceptions import register_exception_handlers
from recoverflow.core.logging import configure_logging, request_id_ctx

logger = logging.getLogger("recoverflow.http")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construct and configure the RecoverFlow FastAPI application."""
    cfg = settings or get_settings()
    configure_logging(cfg.log_level)

    app = FastAPI(
        title=cfg.app_name,
        description=cfg.app_tagline,
        version=cfg.app_version,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_context_middleware(request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        token = request_id_ctx.set(req_id)
        start = time.perf_counter()
        try:
            response = await call_next(request)
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            response.headers["X-Request-ID"] = req_id
            logger.info(
                "%s %s -> %s (%.2fms)",
                request.method,
                request.url.path,
                response.status_code,
                duration_ms,
            )
            return response
        finally:
            request_id_ctx.reset(token)

    register_exception_handlers(app)
    app.include_router(api_router)
    return app


app = create_app()

