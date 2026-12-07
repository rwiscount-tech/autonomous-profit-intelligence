import asyncio
import re
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.exc import SQLAlchemyError

from app.analytics.baseline import DatasetUnavailable, ScopeOutsideDataset, configure_read_only, dataset_metadata, validate_period
from app.analytics.contracts import Category, Period

from .contracts import Budget, Context, OBJECTIVES, Report, Run, Start, TERMINAL, ToolExecution

router = APIRouter(prefix="/api/v1/investigations", tags=["Investigations"])


def error(status, message):
    return JSONResponse({"error": {"message": message}}, status_code=status)


@router.get("/capabilities")
def capabilities(request: Request):
    key = request.app.state.settings.openai_api_key
    active = bool(key and key.get_secret_value().strip())
    return {
        "modes": [
            {"id": "deterministic_demo", "name": "Deterministic Investigation Demo", "available": True},
            {"id": "live_ai", "name": "Live AI Investigation", "available": active},
        ],
        "baseline": "/api/v1/analytics/baseline/run",
        "live_available": active,
        "model": request.app.state.settings.investigation_model,
        "live_explanation": "Credentials configured." if active else "Set OPENAI_API_KEY to enable live AI.",
        "objectives": OBJECTIVES, "categories": list(Category),
        "limits": Budget().model_dump(),
    }


def _context(engine, scope):
    with engine.connect() as db:
        row = dataset_metadata(configure_read_only(db))
        period = scope.period or Period(start=row["start_date"], end=row["end_date"])
        validate_period(period, row)
        return Context(period=period, fingerprint=row["fingerprint"], scope=scope)


@router.post("", response_model=Run, status_code=202)
async def start(request: Request, body: Start):
    settings = request.app.state.settings
    key = settings.openai_api_key
    secrets = [secret.get_secret_value() for secret in (key, settings.postgres_password,
               settings.enterprise_reader_password) if secret and secret.get_secret_value()]
    if any(secret in body.objective for secret in secrets) or re.search(r"sk-[A-Za-z0-9_-]{12,}", body.objective):
        return error(422, "Remove credentials from the investigation objective.")
    if body.mode == "live_ai" and not (key and key.get_secret_value().strip()):
        return error(409, "Live AI requires OPENAI_API_KEY. The deterministic investigation demo is available.")
    manager = request.app.state.investigation_manager
    if len(manager.tasks) + manager.pending >= 2:
        return error(429, "Two investigations are already active.")
    manager.pending += 1
    try:
        context = await asyncio.to_thread(_context, request.app.state.database, body.scope)
        run = await asyncio.to_thread(manager.store.create, uuid4(), body, context,
                                      settings.investigation_model if body.mode == "live_ai" else None)
        manager.launch(run)
        return run
    except (DatasetUnavailable, SQLAlchemyError):
        return error(503, "Apply the investigation migration and ensure the dataset and database are available.")
    except ScopeOutsideDataset:
        return error(422, "The reporting period must fall within the active dataset.")
    finally:
        manager.pending -= 1


@router.get("", response_model=list[Run])
def history(request: Request, offset: Annotated[int, Query(ge=0, le=10000)] = 0,
            limit: Annotated[int, Query(ge=1, le=50)] = 20):
    return request.app.state.investigation_manager.store.list(offset, limit)


def _require(store, identifier):
    run = store.get(identifier)
    if run is None:
        raise HTTPException(404)
    return run


@router.get("/{identifier}", response_model=Run)
def detail(request: Request, identifier: UUID):
    return _require(request.app.state.investigation_manager.store, identifier)


@router.get("/{identifier}/report", response_model=Report)
def report(request: Request, identifier: UUID):
    result = _require(request.app.state.investigation_manager.store, identifier)
    if result.report is None:
        return error(409, "The investigation report is unavailable for this execution state.")
    return result.report


@router.get("/{identifier}/tools/{tool_id}", response_model=ToolExecution)
def tool(request: Request, identifier: UUID, tool_id: UUID):
    result = request.app.state.investigation_manager.store.tool(identifier, tool_id)
    if result is None:
        raise HTTPException(404)
    return result


@router.post("/{identifier}/cancel", status_code=202)
async def cancel(request: Request, identifier: UUID):
    manager = request.app.state.investigation_manager
    await asyncio.to_thread(_require, manager.store, identifier)
    if not manager.cancel(identifier):
        return error(409, "The investigation is no longer running.")
    return {"status": "cancellation_requested"}


@router.get("/{identifier}/events")
async def events(request: Request, identifier: UUID,
                 after: Annotated[int, Query(ge=0, le=2**63-1)] = 0):
    store = request.app.state.investigation_manager.store
    await asyncio.to_thread(_require, store, identifier)
    raw = request.headers.get("last-event-id", "")
    if raw and (not raw.isascii() or not raw.isdigit() or len(raw) > 19 or int(raw) > 2**63-1):
        raise HTTPException(422)
    cursor = max(after, int(raw or "0"))

    async def generate():
        nonlocal cursor
        while not await request.is_disconnected():
            batch = await asyncio.to_thread(store.events, identifier, cursor)
            for event in batch:
                cursor = event.sequence
                yield f"id: {cursor}\ndata: {event.model_dump_json()}\n\n"
            if len(batch) == 50:
                continue
            item = await asyncio.to_thread(store.get, identifier)
            if item and item.state in TERMINAL:
                if await asyncio.to_thread(store.events, identifier, cursor):
                    continue
                yield "event: end\ndata: {}\n\n"
                return
            if not batch:
                yield ": waiting\n\n"
                await asyncio.sleep(0.4)

    return StreamingResponse(generate(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
