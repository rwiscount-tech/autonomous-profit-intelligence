"""Export only aggregate, typed Phase 7 measurements for the frontend."""

import json
import sys

from pydantic import BaseModel, Field


class Population(BaseModel):
    genuine: int = Field(ge=0)
    benign: int = Field(ge=0)
    ambiguous: int = Field(ge=0)


class Stage(BaseModel):
    tp: int = Field(ge=0)
    fp: int = Field(ge=0)
    fn: int = Field(ge=0)
    tn: int = Field(ge=0)
    precision: float | None = Field(ge=0, le=1)
    recall: float | None = Field(ge=0, le=1)
    financial_mae_usd_all_genuine: str = Field(pattern=r"^\d+\.\d{2}$")


class Timing(BaseModel):
    n: int = Field(ge=1)
    median_ms: float = Field(ge=0)


class PublicSummary(BaseModel):
    population: Population
    supported: Stage
    verified: Stage
    accepted_findings: int = Field(ge=0)
    traceable_verified_findings: int = Field(ge=0)
    unsupported_verified_findings: int = Field(ge=0)
    unadjudicated_verified_findings: int = Field(ge=0)
    duplicate_eligible_economic_keys: int = Field(ge=0)
    portfolio_aggregation_error_usd: str = Field(pattern=r"^\d+(?:\.\d{1,2})?$")
    performance: dict[str, Timing]


def export(report):
    return PublicSummary.model_validate({
        **report,
        "performance": {key: report["performance"][key] for key in ("overview", "portfolio", "investigation_margin")},
    }).model_dump()


if __name__ == "__main__":
    print(json.dumps(export(json.load(sys.stdin)), indent=2))
