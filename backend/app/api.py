import logging

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from .database import check_database

health = APIRouter(prefix="/health", tags=["Health"])
api_v1 = APIRouter(prefix="/api/v1", tags=["System"])
logger = logging.getLogger("profit_intelligence")


class HealthStatus(BaseModel):
    status: str


class SystemInfo(BaseModel):
    name: str
    version: str
    environment: str
    execution_mode: str


@health.get("/live")
def live() -> HealthStatus:
    return HealthStatus(status="alive")


@health.get("/ready")
def ready(request: Request) -> HealthStatus:
    try:
        check_database(request.app.state.database)
    except SQLAlchemyError:
        logger.warning(
            "database_unavailable", extra={"request_id": request.state.request_id}
        )
        raise HTTPException(503) from None
    return HealthStatus(status="ready")


@api_v1.get("/system/info")
def system_info(request: Request) -> SystemInfo:
    app = request.app
    settings = app.state.settings
    return SystemInfo(
        name=app.title,
        version=app.version,
        environment=settings.app_environment,
        execution_mode=settings.execution_mode,
    )
