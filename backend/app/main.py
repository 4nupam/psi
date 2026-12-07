"""FastAPI application entry point and modular monolith wiring."""

import logging
import time
import uuid
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import dispose_engine, get_db_session
from app.core.exceptions import AppError, register_exception_handlers
from app.core.logging import configure_logging, organization_id_ctx, request_id_ctx
from app.modules.assistants.router import router as assistants_router
from app.modules.auth.router import router as auth_router
from app.modules.documents.router import router as documents_router
from app.modules.jobs.router import router as jobs_router
from app.modules.public.router import router as public_router
from app.modules.usage.router import router as usage_router

logger = logging.getLogger("app.http")


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    settings.storage_path.mkdir(parents=True, exist_ok=True)
    logger.info("Starting %s v%s", settings.app_name, settings.app_version)
    yield
    await dispose_engine()
    logger.info("Shutdown complete")


def create_app() -> FastAPI:
    """Create and configure the FastAPI modular monolith application."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_context_middleware(request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or f"req_{uuid.uuid4().hex[:12]}"
        token_req = request_id_ctx.set(req_id)
        token_org = organization_id_ctx.set(None)
        started = time.perf_counter()
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = req_id
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            logger.info(
                "%s %s -> %s (%.2fms)",
                request.method,
                request.url.path,
                response.status_code,
                elapsed_ms,
                extra={
                    "extra_data": {
                        "method": request.method,
                        "path": request.url.path,
                        "status_code": response.status_code,
                        "latency_ms": elapsed_ms,
                    }
                },
            )
            return response
        finally:
            request_id_ctx.reset(token_req)
            organization_id_ctx.reset(token_org)

    register_exception_handlers(app)
    app.include_router(auth_router)
    app.include_router(documents_router)
    app.include_router(jobs_router)
    app.include_router(assistants_router)
    app.include_router(usage_router)
    app.include_router(public_router)

    @app.get("/", tags=["Health"])
    async def root() -> dict[str, str]:
        """Root API discovery endpoint."""
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "status": "ok",
            "health": "/health",
            "ready": "/ready",
            "docs": "/docs",
        }

    @app.get("/health", tags=["Health"])
    async def health() -> dict[str, str]:
        """Liveness probe."""
        return {"status": "ok"}

    @app.get("/ready", tags=["Health"])
    async def ready(
        session: Annotated[AsyncSession, Depends(get_db_session)],
    ) -> dict[str, str]:
        """Readiness probe verifying PostgreSQL and pgvector extension."""
        try:
            await session.execute(text("SELECT 1"))
            ext = await session.execute(
                text("SELECT extname FROM pg_extension WHERE extname = 'vector'")
            )
            if ext.scalar_one_or_none() != "vector":
                raise AppError(
                    code="DATABASE_NOT_READY",
                    message="pgvector extension is not installed in PostgreSQL.",
                    status_code=503,
                )
        except AppError:
            raise
        except Exception as exc:
            raise AppError(
                code="DATABASE_NOT_READY",
                message="Database connection check failed.",
                status_code=503,
            ) from exc

        return {"status": "ready", "database": "ok", "pgvector": "ok"}

    return app


app = create_app()
