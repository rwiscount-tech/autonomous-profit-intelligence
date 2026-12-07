from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Identity, Index, MetaData, String, Table, Text, Uuid, func
from sqlalchemy.dialects.postgresql import JSONB

metadata = MetaData(schema="investigation")

run = Table(
    "run", metadata, Column("id", Uuid, primary_key=True), Column("objective", Text, nullable=False),
    Column("mode", String(30), nullable=False), Column("state", String(40), nullable=False),
    Column("context", JSONB, nullable=False), Column("budget", JSONB, nullable=False),
    Column("model", String(120)), Column("report", JSONB),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)
event = Table(
    "event", metadata, Column("sequence", BigInteger, Identity(), primary_key=True),
    Column("run_id", Uuid, ForeignKey(run.c.id), nullable=False),
    Column("kind", String(50), nullable=False), Column("data", JSONB, nullable=False),
    Column("timestamp", DateTime(timezone=True), nullable=False, server_default=func.now()),
)
execution = Table(
    "tool_execution", metadata, Column("id", Uuid, primary_key=True),
    Column("run_id", Uuid, ForeignKey(run.c.id), nullable=False),
    Column("arguments", JSONB, nullable=False), Column("result", JSONB, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)
Index("ix_investigation_event_run", event.c.run_id, event.c.sequence)
Index("ix_investigation_tool_run", execution.c.run_id, execution.c.created_at)
Index("ix_investigation_run_created", run.c.created_at, run.c.id)
