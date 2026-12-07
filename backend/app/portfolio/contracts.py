from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.analytics.contracts import Category, Exposure, Finding, Model, Period
from app.analytics.finance import OpportunityScenario, OpportunityScenarioResult

Outcome = Literal["verified", "verified_with_limitations", "rejected", "insufficient_evidence", "superseded"]
FindingId = Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]
Identity = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Reason = Annotated[str, Field(min_length=4, max_length=500)]


class VerificationRequest(Model):
    investigation_id: UUID | None = None
    candidate_id: FindingId | None = None
    baseline: Finding | None = None
    baseline_period: Period | None = None
    fingerprint: Identity | None = None

    @model_validator(mode="after")
    def select_source(self):
        if self.investigation_id and self.candidate_id and not (self.baseline or self.fingerprint or self.baseline_period):
            return self
        if self.baseline and self.fingerprint and not (self.investigation_id or self.candidate_id):
            return self
        raise ValueError("Supply an investigation and candidate ID or a baseline finding and fingerprint")


class Batch(Model):
    candidates: Annotated[list[VerificationRequest], Field(min_length=1, max_length=40)]


class Verification(Model):
    id: UUID
    investigation_id: UUID | None
    candidate_id: FindingId
    fingerprint: Identity
    opportunity_id: Identity | None
    outcome: Outcome
    created_at: datetime
    original: Finding
    recalculated: Finding | None
    discrepancies: dict[str, Decimal]
    reason: str
    limitations: list[str]
    method: str
    elapsed_ms: float
    reconciliation_ms: float | None = None


class Opportunity(Model):
    id: Identity
    fingerprint: Identity
    category: Category
    state: str
    created_at: datetime
    updated_at: datetime
    priority: int
    title: str
    owner: str
    entity_ids: list[UUID]
    exposure_ids: list[str]
    exposures: list[Exposure]
    relationships: list[str]
    verification_outcome: Outcome
    assumptions: list[str]
    potential_recovery: Decimal | None = None
    future_savings: Decimal | None = None
    implementation_cost: Decimal | None = None
    annual_operating_cost: Decimal | None = None


class Portfolio(Model):
    totals: dict[str, Decimal]
    outcomes: dict[str, int]
    unique_exposures: int
    excluded_overlap: int
    items: list[Opportunity]


class ProposalInput(Model):
    opportunity_id: Identity
    scenario: OpportunityScenario | None = None


class RevisionInput(Model):
    version: Annotated[int, Field(ge=1)]
    scenario: OpportunityScenario | None = None
    reason: Reason


class Transition(Model):
    action: Literal["submit", "approve", "reject", "request_changes", "cancel"]
    version: Annotated[int, Field(ge=1)]
    reason: Reason
    confirm: bool = False


class Simulate(Model):
    version: Annotated[int, Field(ge=1)]
    confirm: Literal[True]


class Proposal(Model):
    id: UUID
    opportunity_id: Identity
    version: int
    state: str
    created_at: datetime
    updated_at: datetime
    simulation_only: Literal[True]
    owner: str
    action: str
    justification: str
    requirements: list[str]
    risks: list[str]
    expected_outcome: str
    related_verification_ids: list[UUID]
    exposure_ids: list[str]
    scenario: OpportunityScenario | None
    modeled_outcome: OpportunityScenarioResult | None
    realized_financial_benefit: None
    realized_explanation: str


class Simulation(Model):
    id: UUID
    proposal_id: UUID
    version: int
    created_at: datetime
    status: Literal["simulated"]
    action: str
    simulation_only: Literal[True]
    expected_operational_effect: str
    assumptions: OpportunityScenario | None
    simulated_financial_outcome: OpportunityScenarioResult | None
    realized_financial_benefit: None
    realized_explanation: str
    limitations: list[str]


class Audit(Model):
    id: UUID
    proposal_id: UUID
    version: int
    previous_state: str
    new_state: str
    created_at: datetime
    actor: str
    reason: str
    assumptions: OpportunityScenario | None
    new_assumptions: OpportunityScenario | None


class OpportunityDetail(Model):
    opportunity: Opportunity
    verifications: list[Verification]


class ProposalDetail(Model):
    proposal: Proposal
    history: list[Audit]
    simulations: list[Simulation]
