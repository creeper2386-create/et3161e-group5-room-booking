"""FastAPI application entrypoint – ET3161E Group 5 Room Reservation System."""

import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api import (
    admin,
    analytics_archive,
    approvals,
    auth,
    availability,
    handover,
    requests,
    scheduling,
    uis_web,
)
from app.core.config import get_settings
from app.core.logging_config import configure_logging
from app.db.database import SessionLocal, init_db
from app.db.seed import seed_database
from app.domain.exceptions import DomainError

logger = logging.getLogger(__name__)
STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    init_db()
    with SessionLocal() as db:
        seed_database(db)
    logger.info("application_started", extra={"action": "STARTUP"})
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "ET3161E Group 5 Course Project – Classroom & Computer Lab Reservation Management "
            "System compliant with KHĐTKT.QT.13 (Decision 3294/QĐ-ĐHKT-KHĐTKT)."
        ),
        lifespan=lifespan,
    )

    @app.middleware("http")
    async def request_timing_middleware(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        if request.url.path.startswith("/api/"):
            logger.info(
                "api_request",
                extra={
                    "action": f"{request.method} {request.url.path}",
                    "status_code": response.status_code,
                    "duration_ms": duration_ms,
                },
            )
        return response

    @app.exception_handler(DomainError)
    async def domain_error_handler(_request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message, "details": exc.details},
        )

    @app.get("/health", tags=["Health"])
    def health() -> dict:
        return {
            "status": "ok",
            "version": settings.app_version,
            "service": "room-booking-qt13",
        }

    app.include_router(auth.router)
    app.include_router(availability.router)
    app.include_router(requests.router)
    app.include_router(approvals.router)
    app.include_router(scheduling.router)
    app.include_router(handover.router)
    app.include_router(uis_web.router)
    app.include_router(analytics_archive.router)
    app.include_router(admin.router)

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(str(STATIC_DIR / "index.html"))

    return app


app = create_app()
