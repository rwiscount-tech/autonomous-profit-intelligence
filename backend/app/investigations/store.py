from sqlalchemy import func, insert, select, update

from .contracts import Event, Run, TERMINAL, ToolExecution
from .schema_v1 import event, execution, run


class Store:
    def __init__(self, engine):
        self.engine = engine

    def create(self, identifier, request, context, model):
        with self.engine.begin() as db:
            row = db.execute(insert(run).values(
                id=identifier, objective=request.objective, mode=request.mode, state="created",
                context=context.model_dump(mode="json"), budget=request.budget.model_dump(mode="json"), model=model,
            ).returning(run)).mappings().one()
            db.execute(insert(event).values(run_id=identifier, kind="created", data={"mode": request.mode}))
            return Run.model_validate(row)

    def get(self, identifier):
        with self.engine.connect() as db:
            row = db.execute(select(run).where(run.c.id == identifier)).mappings().one_or_none()
            return Run.model_validate(row) if row else None

    def list(self, offset, limit):
        with self.engine.connect() as db:
            rows = db.execute(select(run).order_by(run.c.created_at.desc(), run.c.id).offset(offset).limit(limit)).mappings()
            return [Run.model_validate({**row, "report": None}) for row in rows]

    def transition(self, identifier, state, report=None):
        with self.engine.begin() as db:
            changed = db.execute(update(run).where(run.c.id == identifier, run.c.state.not_in(TERMINAL)).values(
                state=state, updated_at=func.now(), report=report.model_dump(mode="json") if report else None,
            )).rowcount
            if changed:
                db.execute(insert(event).values(run_id=identifier, kind=state, data={
                    "termination": report.termination if report else None,
                }))

    def append(self, identifier, kind, **data):
        with self.engine.begin() as db:
            db.execute(insert(event).values(run_id=identifier, kind=kind, data=data))

    def log_tool(self, identifier, tool_id, arguments, result):
        with self.engine.begin() as db:
            db.execute(insert(execution).values(run_id=identifier, id=tool_id, arguments=arguments,
                                               result=result.model_dump(mode="json")))
            db.execute(insert(event).values(run_id=identifier, kind="tool_completed", data={
                "id": str(tool_id), "tool": result.tool, "status": result.status, "ms": result.ms,
                "error": result.error, "findings": len(result.findings), "calculations": len(result.calculations),
            }))

    def events(self, identifier, after):
        with self.engine.connect() as db:
            rows = db.execute(select(event).where(event.c.run_id == identifier, event.c.sequence > after)
                              .order_by(event.c.sequence).limit(50)).mappings()
            return [Event.model_validate({key: row[key] for key in ("sequence", "kind", "data", "timestamp")}) for row in rows]

    def tool(self, identifier, tool_id):
        with self.engine.connect() as db:
            row = db.execute(select(execution.c.id, execution.c.arguments, execution.c.result).where(
                execution.c.run_id == identifier, execution.c.id == tool_id
            )).mappings().one_or_none()
            return ToolExecution.model_validate(row) if row else None

    def recover(self):
        with self.engine.begin() as db:
            if db.scalar(select(func.to_regclass("investigation.run"))) is None:
                return
            ids = list(db.scalars(update(run).where(run.c.state.not_in(TERMINAL)).values(
                state="failed", updated_at=func.now()).returning(run.c.id)))
            if ids:
                db.execute(insert(event), [{"run_id": identifier, "kind": "failed",
                                             "data": {"termination": "backend_restart"}} for identifier in ids])
