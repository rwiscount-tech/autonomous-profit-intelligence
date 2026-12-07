import asyncio
import json
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from http import HTTPStatus
from time import perf_counter
from uuid import uuid4

from sqlalchemy.exc import SQLAlchemyError

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.middleware.base import RequestResponseEndpoint

from .api import api_v1, health
from .analytics.api import router as analytics_router
from .config import Settings
from .database import create_database_engine
from .investigations.api import router as investigations_router
from .investigations.orchestrator import Manager
from .investigations.store import Store
from .portfolio.api import router as portfolio_router
from . import enterprise as enterprise_api  # Registers the enterprise routes.

logger = logging.getLogger("profit_intelligence")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        event = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": record.levelname,
            "event": record.getMessage(),
        }
        for field in ("request_id", "method", "status_code", "duration_ms", "error_type"):
            if hasattr(record, field):
                event[field] = getattr(record, field)
        return json.dumps(event)


def error_response(request: Request, status: int, headers: dict | None = None) -> JSONResponse:
    try:
        message = HTTPStatus(status).phrase
    except ValueError:
        message = "Request failed"
    return JSONResponse(
        status_code=status,
        content={"error": {"message": message, "request_id": request.state.request_id}},
        headers=headers,
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        previous_level = logger.level
        previous_propagate = logger.propagate
        logger.setLevel(settings.log_level)
        logger.propagate = False
        logger.addHandler(handler)
        try:
            app.state.database = create_database_engine(settings)
            store = Store(app.state.database)
            app.state.investigation_manager = Manager(settings, store)
            try:
                await asyncio.to_thread(store.recover)
            except SQLAlchemyError:
                logger.warning("investigation_recovery_unavailable")
            logger.info("application_started")
            try:
                yield
            finally:
                await app.state.investigation_manager.close()
                app.state.database.dispose()
                logger.info("application_stopped")
        finally:
            logger.removeHandler(handler)
            logger.setLevel(previous_level)
            logger.propagate = previous_propagate

    app = FastAPI(
        title="Autonomous Profit Intelligence Engine",
        version="0.1.0",
        description="System health and synthetic enterprise overview.",
        lifespan=lifespan,
    )
    app.state.settings = settings

    @app.middleware("http")
    async def request_context(request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = str(uuid4())
        request.state.request_id = request_id
        started = perf_counter()
        try:
            response = await call_next(request)
        except Exception as exc:
            logger.error(
                "request_failed",
                extra={"request_id": request_id, "error_type": type(exc).__name__},
            )
            response = error_response(request, 500)
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "request_completed",
            extra={
                "request_id": request_id,
                "method": request.method,
                "status_code": response.status_code,
                "duration_ms": round((perf_counter() - started) * 1000, 2),
            },
        )
        return response

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        return error_response(request, exc.status_code, exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        return error_response(request, 422)

    app.include_router(health)
    app.include_router(api_v1)
    app.include_router(analytics_router)
    app.include_router(investigations_router)
    app.include_router(portfolio_router)
    return app


app = create_app()
