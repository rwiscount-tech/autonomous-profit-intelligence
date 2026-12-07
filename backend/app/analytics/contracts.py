from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Period(Model):
    start: date
    end: date

    @model_validator(mode="after")
    def check_interval(self):
        if not 0 < (self.end - self.start).days <= 1830:
            raise ValueError("Specify a half-open interval of 1–1830 days")
        return self


class Category(StrEnum):
    EXPENSE = "expense"
    PROCUREMENT = "procurement"
    MARGIN = "margin"


class Status(StrEnum):
    SIGNAL = "anomaly_detected"
    SUPPORTED = "supported_candidate"
    LEGITIMATE = "legitimate_activity"
    INSUFFICIENT = "insufficient_evidence"


class Classification(StrEnum):
    LOSS = "observed_historical_loss"
    OUTSTANDING = "preventable_outstanding_payment"
    POLICY = "observed_policy_variance"
    RECOVERY = "potential_one_time_recovery"
    RECURRING = "estimated_recurring_gross_savings"
    CONTRIBUTION = "estimated_incremental_contribution_profit"
    AVOIDED = "avoided_future_expenditure"
    CAPITAL = "released_working_capital"
    CAPACITY = "released_employee_capacity"
    IMPLEMENTATION = "implementation_cost"
    OPERATING = "ongoing_operating_cost"
    FIRST_YEAR = "estimated_first_year_net_benefit"
    STEADY = "estimated_steady_state_annual_net_benefit"
    REALIZED = "realized_financial_benefit"


Ids = Annotated[tuple[UUID, ...], Field(max_length=30)]
Money = Annotated[Decimal, Field(ge=0, max_digits=20, decimal_places=2)]


class EntityFilters(Model):
    vendors: Ids = ()
    products: Ids = ()
    stores: Ids = ()


class Scope(Model):
    period: Period | None = None
    categories: Annotated[tuple[Category, ...], Field(min_length=1, max_length=3)] = tuple(Category)
    entities: EntityFilters = Field(default_factory=EntityFilters)
    materiality: Money = Decimal("1.00")
    limit_per_status: Annotated[int, Field(ge=1, le=100)] = 50

    @model_validator(mode="after")
    def unique_categories(self):
        if len(set(self.categories)) != len(self.categories):
            raise ValueError("Categories must be unique")
        return self


class AnalysisRequest(Model):
    scope: Scope = Field(default_factory=Scope)


class Limitation(Model):
    code: str
    detail: str


class Assumption(Model):
    description: str


class Signal(Model):
    category: Category
    detector: str
    metric: str
    observed: Decimal
    expected: Decimal
    absolute_variance: Decimal
    relative_variance_pct: Decimal | None
    period: Period
    materiality_threshold: Decimal
    entity_ids: tuple[UUID, ...] = ()


class Evidence(Model):
    entity: str
    record_id: UUID
    period: Period
    purpose: str
    operation: str
    fields: dict[str, str]
    classification: Literal["supporting", "contradictory"]


class Exposure(Model):
    classification: Classification
    amount: Decimal
    lower_bound: Decimal
    upper_bound: Decimal
    exposure_ids: tuple[str, ...]
    currency: Literal["USD"] = "USD"


class ImpactEstimate(Model):
    classification: Classification
    amount: Decimal
    assumptions: tuple[Assumption, ...]
    currency: Literal["USD"] = "USD"


class Finding(Model):
    finding_id: str
    category: Category
    subtype: str
    status: Status
    period: Period
    entity_ids: tuple[UUID, ...]
    anomaly: Signal
    root_cause_code: str
    root_cause: str
    supporting_evidence: tuple[Evidence, ...] = ()
    contradictory_evidence: tuple[Evidence, ...] = ()
    exposure: tuple[Exposure, ...] = ()
    potential_benefit: tuple[ImpactEstimate, ...] = ()
    methodology: str
    assumptions: tuple[Assumption, ...] = ()
    evidence_completeness: Literal["sufficient_for_candidate", "partial"]
    unresolved_questions: tuple[str, ...] = ()
    exposure_ids: tuple[str, ...]
    next_steps: tuple[str, ...] = ()


class DomainStats(Model):
    duration_ms: float
    anomalies: int
    candidates: int
    legitimate: int
    insufficient: int
    omitted: int
    duplicate_candidates: int
    evidence_references: int


class Result(Model):
    execution_id: UUID
    dataset_fingerprint: str
    enterprise_name: str
    reporting_period: Period
    mode: Literal["deterministic_baseline"] = "deterministic_baseline"
    duration_ms: float
    anomaly_count: int
    candidate_count: int
    legitimate_count: int
    insufficient_count: int
    domains: dict[Category, DomainStats]
    findings: list[Finding]
    exposure_totals: dict[Classification, Decimal]
    limitations: list[Limitation]


class ComparisonRequest(Model):
    previous: Period
    current: Period
    entities: EntityFilters = Field(default_factory=EntityFilters)
    dimension: Literal["enterprise", "category", "product", "store", "region", "promotion"] = "enterprise"
    group_limit: Annotated[int, Field(ge=1, le=50)] = 20
    variance_materiality: Money = Decimal("100.00")
    variance_relative_pct: Annotated[Decimal, Field(ge=0, le=100, decimal_places=2)] = Decimal("10.00")

    @model_validator(mode="after")
    def nonoverlapping(self):
        if self.previous.end > self.current.start:
            raise ValueError("Comparison periods must be chronological and nonoverlapping")
        return self


class Contribution(Model):
    units: int
    gross: Decimal
    discounts: Decimal
    refunds: Decimal
    net_sales: Decimal
    gross_cogs: Decimal
    recovered_cogs: Decimal
    recognized_cogs: Decimal
    fulfillment: Decimal
    contribution_profit: Decimal
    margin_pct: Decimal | None
