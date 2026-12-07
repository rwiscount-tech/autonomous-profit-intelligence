from decimal import Decimal, ROUND_HALF_UP
from typing import Annotated, Literal

from pydantic import Field

from .contracts import Assumption, Classification, Exposure, ImpactEstimate, Model, Money

ZERO = Decimal("0")
CENT = Decimal("0.01")


def money(value):
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def relative_pct(observed, expected):
    return money((observed - expected) * 100 / abs(expected)) if abs(expected) >= 1 else None


def exposure(classification, amount, identifiers, lower=None, upper=None):
    return Exposure(
        classification=classification, amount=money(amount), exposure_ids=tuple(sorted(set(identifiers))),
        lower_bound=money(amount if lower is None else lower),
        upper_bound=money(amount if upper is None else upper),
    )


Rate = Annotated[Decimal, Field(ge=0, le=1, max_digits=8)]
Months = Annotated[int, Field(ge=0, le=120)]


class Recurrence(Model):
    observed_excess: Money
    observed_eligible_units: Annotated[int, Field(gt=0)]
    future_eligible_units_per_year: Annotated[int, Field(gt=0)]
    independent_observed_periods: Annotated[int, Field(ge=2)]
    remaining_contract_months: Annotated[int, Field(gt=0, le=120)]
    comparable_volume_basis: Annotated[str, Field(min_length=1, max_length=500)]


class Scenario(Model):
    name: Literal["conservative", "base", "optimistic"]
    recovery_rate: Rate
    future_realization_rate: Rate
    implementation_cost: Money
    annual_operating_cost: Money
    delay_months: Months
    recovery_month: Annotated[int, Field(ge=1, le=120)]


class ScenarioResult(Model):
    scenario: Scenario
    estimates: list[ImpactEstimate]
    roi_pct: Decimal | None
    payback_months: int | None


class ConditionalScenario(Model):
    name: Literal["conservative", "base", "optimistic"]
    implementation_cost: Money
    additional_costs: Money
    horizon_months: Annotated[int, Field(ge=1, le=120)]


class PaymentPrevention(ConditionalScenario):
    kind: Literal["payment_prevention"]
    preventable_rate: Rate
    acknowledge_contingent_eligibility: Literal[True]


class PromotionImprovement(ConditionalScenario):
    kind: Literal["promotion_improvement"]
    eliminable_rate: Rate
    demand_contribution_loss: Money
    acknowledge_fixed_volume_basis: Literal[True]


OpportunityScenario = Scenario | PaymentPrevention | PromotionImprovement


class ConditionalEstimate(Model):
    classification: Literal[
        "modeled_gross_payment_prevention", "modeled_net_cash_benefit",
        "conditional_gross_contribution_improvement", "assumed_demand_contribution_loss",
        "modeled_net_contribution_improvement", "implementation_cost", "additional_horizon_costs",
    ]
    amount: Decimal
    assumptions: tuple[Assumption, ...]
    currency: Literal["USD"] = "USD"


class ConditionalScenarioResult(Model):
    scenario: PaymentPrevention | PromotionImprovement
    estimates: list[ConditionalEstimate]
    roi_pct: Decimal | None
    payback_months: None = None


OpportunityScenarioResult = ScenarioResult | ConditionalScenarioResult


def model_conditional_opportunity(exposure: Decimal, scenario: PaymentPrevention | PromotionImprovement):
    """Project a single eligible exposure over the supplied horizon, without recurrence."""
    if exposure < ZERO:
        raise ValueError("Eligible exposure must be nonnegative")
    costs = scenario.implementation_cost + scenario.additional_costs
    if isinstance(scenario, PaymentPrevention):
        gross = money(exposure * scenario.preventable_rate)
        net = money(gross - costs)
        figures = [("modeled_gross_payment_prevention", gross), ("modeled_net_cash_benefit", net)]
        basis = (
            "One-time prevention assumes the modeled proportion can legally and operationally be stopped "
            "within the horizon. Outstanding evidence alone does not establish that eligibility."
        )
    else:
        gross = money(exposure * scenario.eliminable_rate)
        net = money(gross - scenario.demand_contribution_loss - costs)
        figures = [
            ("conditional_gross_contribution_improvement", gross),
            ("assumed_demand_contribution_loss", scenario.demand_contribution_loss),
            ("modeled_net_contribution_improvement", net),
        ]
        basis = (
            "Gross improvement assumes fixed sales volume and otherwise unchanged economics. Demand loss "
            "is a separate contribution adjustment at the corrected policy economics, net of associated "
            "sales, refunds, recognized COGS and variable costs. It excludes the discount effect already modeled."
        )
    assumptions = (
        Assumption(description=basis),
        Assumption(description=f"Amounts cover the selected {scenario.horizon_months}-month horizon without annualization."),
    )
    figures.extend([
        ("implementation_cost", scenario.implementation_cost),
        ("additional_horizon_costs", scenario.additional_costs),
    ])
    return ConditionalScenarioResult(
        scenario=scenario,
        estimates=[ConditionalEstimate(classification=label, amount=value, assumptions=assumptions)
                   for label, value in figures],
        roi_pct=money(net * 100 / costs) if costs else None,
    )


def model_opportunity(historical_loss: Money, scenario: Scenario, recurrence: Recurrence | None = None,
                      *, one_time_obligation: bool = False) -> ScenarioResult:
    if historical_loss < ZERO:
        raise ValueError("Historical loss must be nonnegative")
    if one_time_obligation and recurrence is not None:
        raise ValueError("One-time obligations cannot provide recurring exposure")
    recovery = money(historical_loss * scenario.recovery_rate)
    monthly = ZERO
    active = 0
    if recurrence:
        active = max(0, recurrence.remaining_contract_months - scenario.delay_months)
        monthly = money(recurrence.observed_excess * recurrence.future_eligible_units_per_year
                        * scenario.future_realization_rate / recurrence.observed_eligible_units / 12)
    operating = money(scenario.annual_operating_cost / 12)
    operating_months = active if recurrence else max(0, 12 - scenario.delay_months)
    active_year = min(active, max(0, 12 - scenario.delay_months))
    operating_year = min(operating_months, max(0, 12 - scenario.delay_months))
    year_recovery = recovery if max(scenario.recovery_month, scenario.delay_months + 1) <= 12 else ZERO
    first_year = money(year_recovery + monthly * active_year - operating * operating_year - scenario.implementation_cost)
    basis = (Assumption(description="Implementation cost at inception. Recovery follows implementation; costs and benefits post at month-end. Without a recurring contract, operating costs are modeled through month twelve."),)
    estimates = [
        ImpactEstimate(classification=Classification.RECOVERY, amount=recovery, assumptions=basis),
        ImpactEstimate(classification=Classification.IMPLEMENTATION, amount=scenario.implementation_cost, assumptions=basis),
        ImpactEstimate(classification=Classification.FIRST_YEAR, amount=first_year, assumptions=basis),
        ImpactEstimate(classification=Classification.OPERATING, amount=operating * operating_year, assumptions=basis),
    ]
    if recurrence and active:
        recurrence_basis = (*basis, Assumption(description=recurrence.comparable_volume_basis))
        estimates += [
            ImpactEstimate(classification=Classification.RECURRING, amount=monthly * min(12, active),
                           assumptions=recurrence_basis),
        ]
        if active >= 12:
            estimates.append(ImpactEstimate(classification=Classification.STEADY,
                                            amount=(monthly - operating) * 12, assumptions=recurrence_basis))
    investment = scenario.implementation_cost
    balance = -investment
    payback = None
    recovery_month = max(scenario.recovery_month, scenario.delay_months + 1)
    for month in range(1, max(recovery_month, scenario.delay_months + active, scenario.delay_months + operating_months) + 1):
        if scenario.delay_months < month <= scenario.delay_months + active:
            balance += monthly
        if scenario.delay_months < month <= scenario.delay_months + operating_months:
            balance -= operating
        if month == recovery_month:
            balance += recovery
        if investment > ZERO and balance >= ZERO and payback is None:
            payback = month
    if balance < ZERO:
        payback = None
    return ScenarioResult(scenario=scenario, estimates=estimates,
                          roi_pct=money(first_year * 100 / investment) if investment else None,
                          payback_months=payback)


def split_paid_excess(gross_excess, credit, net_invoice, paid, *, line_attribution_known):
    """Return excess remaining after credits and bounded attribution to cash."""
    net_excess = max(ZERO, gross_excess - credit)
    paid = min(max(ZERO, paid), net_invoice)
    lower = max(ZERO, paid - (net_invoice - net_excess))
    upper = min(net_excess, paid)
    central = lower if line_attribution_known else min(upper, max(lower, money(net_excess * paid / net_invoice))) if net_invoice else ZERO
    return net_excess, central, lower, upper
