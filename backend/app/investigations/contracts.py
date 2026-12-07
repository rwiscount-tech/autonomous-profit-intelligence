from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, StringConstraints

from app.analytics.contracts import Evidence, Finding, Model, Period, Scope, Status

Mode = Literal["deterministic_demo", "live_ai"]
State = Literal["created", "planning", "investigating", "evaluating", "synthesizing",
                "completed", "completed_with_limitations", "failed", "cancelled", "budget_exhausted"]
TERMINAL = ("completed", "completed_with_limitations", "failed", "cancelled", "budget_exhausted")

FLAGSHIP = " ".join((
    "Investigate why contribution profitability declined disproportionately to revenue in 2024.",
    "Identify the underlying financial drivers, distinguish legitimate business changes from",
    "avoidable inefficiencies, and prioritize management actions supported by financial evidence.",
))
OBJECTIVES = {
    "Enterprise Profit Audit": "Assess contribution profitability and identify material expense, procurement and margin exposures.",
    "Margin Deterioration Investigation": FLAGSHIP,
    "Supplier Compliance Investigation": "Investigate supplier contract compliance and distinguish billed price variance from authorized terms.",
    "Expense Recovery Investigation": "Investigate overlapping service invoices, duplicate settlement and currently outstanding charges.",
    "Promotion Profitability Investigation": "Investigate approved promotions, discount stacking and booked contribution impacts.",
    "Custom Executive Objective": "",
}


class Budget(Model):
    steps: Annotated[int, Field(ge=1, le=12)] = 12
    tools: Annotated[int, Field(ge=1, le=20)] = 20
    seconds: Annotated[int, Field(ge=5, le=120)] = 120


class Start(Model):
    objective: Annotated[str, StringConstraints(strip_whitespace=True, min_length=12, max_length=1500)]
    mode: Mode = "deterministic_demo"
    scope: Scope = Field(default_factory=Scope)
    budget: Budget = Field(default_factory=Budget)


class Context(Model):
    scope: Scope
    period: Period
    fingerprint: str


class Query(Model):
    period: Period | None = None
    previous: Period | None = None
    finding_id: Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")] | None = None
    offset: Annotated[int, Field(ge=0, le=100)] = 0
    limit: Annotated[int, Field(ge=1, le=8)] = 5
    status: Status | None = None
    balanced: bool = False


class ToolResult(Model):
    tool: str
    status: Literal["ok", "error"]
    data: dict = Field(default_factory=dict)
    findings: list[Finding] = Field(default_factory=list, max_length=8)
    evidence: list[Evidence] = Field(default_factory=list, max_length=32)
    calculations: dict[str, str] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)
    ms: float = 0
    error: str | None = None


class Hypothesis(Model):
    id: str
    question: str
    status: Literal["proposed", "under_investigation", "supported", "rejected", "insufficient_evidence"]
    entity_ids: list[UUID] = Field(default_factory=list)
    supporting_refs: list[str] = Field(default_factory=list)
    contradictory_refs: list[str] = Field(default_factory=list)
    missing: str | None = None
    next_action: str | None = None


class Usage(Model):
    decisions: int = 0
    retries: int = 0
    reasoning_tokens: int = 0
    provider_ms: float = 0
    tool_ms: float = 0
    synthesis_ms: float = 0
    tool_invocations: int = 0
    model_requests: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    estimated_cost: Decimal | None = None


class Report(Model):
    investigation_id: UUID
    objective: str
    mode: Mode
    fingerprint: str
    scope: Scope
    period: Period
    status: State
    summary: str
    observations: list[str]
    hypotheses: list[Hypothesis]
    findings: list[Finding]
    finding_sources: dict[str, list[str]] = Field(default_factory=dict)
    financial_exposure: dict[str, Decimal]
    calculations: dict[str, dict[str, str]]
    assumptions: list[str]
    limitations: list[str]
    unresolved: list[str]
    follow_up: list[str]
    usage: Usage
    duration_ms: float
    termination: str


class Run(Model):
    id: UUID
    objective: str
    mode: Mode
    state: State
    context: Context
    budget: Budget
    model: str | None
    created_at: datetime
    updated_at: datetime
    report: Report | None = None


class Event(Model):
    sequence: int
    kind: str
    data: dict
    timestamp: datetime


class ToolExecution(Model):
    id: UUID
    arguments: dict
    result: ToolResult
