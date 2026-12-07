from fastapi import APIRouter, HTTPException, Request

from .baseline import DatasetUnavailable, ScopeOutsideDataset, configure_read_only, dataset_metadata, run_baseline, validate_period
from .contracts import AnalysisRequest, ComparisonRequest, Model, Money, Result
from .finance import Recurrence, Scenario, ScenarioResult, model_opportunity
from .variance import Comparison, compare

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])


class ScenarioRequest(Model):
    historical_loss: Money
    scenario: Scenario
    recurrence: Recurrence | None = None
    one_time_obligation: bool = False


@router.get("/capabilities")
def capabilities() -> dict[str, list[str] | str]:
    return {
        "mode": "deterministic_baseline",
        "expense": ["invoice_reference_and_service_overlap", "payment_allocations"],
        "procurement": ["effective_contract_compliance", "volume_tiers", "purchase_price_variance"],
        "margin": ["contribution_margin", "margin_variance", "promotion_policy", "fulfillment_policy_and_peers"],
        "financial_modeling": ["recovery_scenarios", "eligible_recurring_scenarios", "first_year_net_benefit"],
    }


@router.post("/baseline/run")
def baseline(request: Request, data: AnalysisRequest) -> Result:
    try:
        with request.app.state.database.connect() as connection:
            return run_baseline(configure_read_only(connection), data)
    except DatasetUnavailable:
        raise HTTPException(409) from None
    except ScopeOutsideDataset:
        raise HTTPException(422) from None


@router.post("/comparison")
def comparison(request: Request, data: ComparisonRequest) -> Comparison:
    try:
        with request.app.state.database.connect() as connection:
            connection = configure_read_only(connection)
            row = dataset_metadata(connection)
            validate_period(data.previous, row)
            validate_period(data.current, row)
            return compare(connection, data)
    except DatasetUnavailable:
        raise HTTPException(409) from None
    except ScopeOutsideDataset:
        raise HTTPException(422) from None


@router.post("/impact/scenario")
def scenario(data: ScenarioRequest) -> ScenarioResult:
    try:
        return model_opportunity(data.historical_loss, data.scenario, data.recurrence,
                                 one_time_obligation=data.one_time_obligation)
    except ValueError:
        raise HTTPException(422) from None
