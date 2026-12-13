"""FundLens API.

uvicorn backend.app.main:app --reload
"""

from __future__ import annotations

import logging

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, OperationalError

from backend.app.api import assistant, routes
from backend.app.core.db import reader_engine
from backend.app.core.logging import configure_logging, log_requests
from backend.app.core.security import require_token
from backend.app.schemas import Health
from etl.config import settings
from semantic.engine import SemanticError

log = logging.getLogger("fundlens.api")


def create_app() -> FastAPI:
    configure_logging()
    app = FastAPI(
        title="FundLens API",
        version="1.0.0",
        description="Governed fundraising metrics on the public Goteo dataset (2017-2019, EUR).",
    )
    app.middleware("http")(log_requests)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )
    guarded = [Depends(require_token)]
    app.include_router(routes.router, prefix="/api/v1", dependencies=guarded)
    app.include_router(assistant.router, prefix="/api/v1/assistant", dependencies=guarded)

    @app.exception_handler(SemanticError)
    def semantic_error(request: Request, error: SemanticError) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, 422)

    @app.exception_handler(DBAPIError)
    def database_error(request: Request, error: DBAPIError) -> JSONResponse:
        log.error("database error", extra={"fields": {"kind": type(error.orig).__name__}})
        if isinstance(error, OperationalError) and "timeout" not in str(error.orig):
            return JSONResponse({"detail": "The database is not reachable"}, 503)
        return JSONResponse({"detail": "The query could not be completed"}, 500)

    @app.get("/api/health", tags=["monitoring"])
    def health() -> Health:
        try:
            with reader_engine().connect() as connection:
                connection.execute(text("SELECT 1"))
            reachable = True
        except DBAPIError:
            reachable = False
        return Health(
            status="ok" if reachable else "degraded",
            database=reachable,
            assistant_mode="live" if settings.anthropic_api_key else "demo",
        )

    return app


app = create_app()
