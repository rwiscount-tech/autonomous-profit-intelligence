from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, Index, Integer, MetaData, Numeric, String, Table, UniqueConstraint, Uuid, func
from sqlalchemy.dialects.postgresql import JSONB

from app.investigations.schema_v1 import run

metadata = MetaData(schema="investigation")


def created():
    return Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now())


def updated():
    return Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now())


opportunity = Table(
    "opportunity", metadata,
    Column("id", String(64), primary_key=True),
    Column("fingerprint", String(64), nullable=False),
    Column("category", String(20), nullable=False),
    Column("state", String(20), nullable=False),
    Column("priority", Integer, nullable=False),
    Column("largest_amount", Numeric(20,2), nullable=False),
    Column("data", JSONB, nullable=False), created(), updated(),
    CheckConstraint("state IN ('eligible','overlap_review')"),
)
verification = Table(
    "verification", metadata, Column("id", Uuid, primary_key=True),
    Column("request_key", String(64), nullable=False, unique=True),
    Column("investigation_id", Uuid, ForeignKey(run.c.id)),
    Column("candidate_id", String(32), nullable=False),
    Column("fingerprint", String(64), nullable=False),
    Column("opportunity_id", String(64), ForeignKey(opportunity.c.id)),
    Column("outcome", String(35), nullable=False),
    Column("data", JSONB, nullable=False), created(),
)
proposal = Table(
    "remediation_proposal", metadata, Column("id", Uuid, primary_key=True),
    Column("opportunity_id", String(64), ForeignKey(opportunity.c.id), nullable=False),
    Column("version", Integer, nullable=False),
    Column("state", String(30), nullable=False),
    Column("data", JSONB, nullable=False), created(), updated(),
    CheckConstraint("version > 0"),
    CheckConstraint("state IN ('draft','pending_approval','approved','rejected','changes_requested','cancelled','simulated')"),
)
approval = Table(
    "remediation_approval", metadata, Column("id", Uuid, primary_key=True),
    Column("proposal_id", Uuid, ForeignKey(proposal.c.id), nullable=False),
    Column("version", Integer, nullable=False),
    Column("previous_state", String(30), nullable=False),
    Column("new_state", String(30), nullable=False),
    Column("data", JSONB, nullable=False), created(),
)
simulation = Table(
    "remediation_simulation", metadata, Column("id", Uuid, primary_key=True),
    Column("proposal_id", Uuid, ForeignKey(proposal.c.id), nullable=False),
    Column("version", Integer, nullable=False),
    Column("data", JSONB, nullable=False), created(),
    UniqueConstraint("proposal_id","version"),
)
Index("ix_verification_portfolio", verification.c.fingerprint, verification.c.opportunity_id)
Index("ix_opportunity_portfolio", opportunity.c.fingerprint, opportunity.c.state, opportunity.c.priority)
Index("ix_remediation_approval_proposal", approval.c.proposal_id, approval.c.created_at)
