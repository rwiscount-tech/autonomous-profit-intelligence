from datetime import date, timedelta
from decimal import Decimal as D
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.analytics.baseline import deduplicate, financial_totals
from app.analytics.contracts import AnalysisRequest, Classification, Period, Status
from app.analytics.expense import analyze_payment_allocations, compare_invoice_records
from app.analytics.finance import Recurrence, Scenario, model_opportunity, money, relative_pct, split_paid_excess
from app.analytics.margin import analyze_margin_row, contribution
from app.analytics.procurement import applicable_rate, compare_invoice_to_contract
from app.analytics.variance import margin_bridge, procurement_bridge
from evaluation.score import classify, match

DAY = date(2024, 2, 1)
PERIOD = Period(start=DAY, end=DAY + timedelta(days=60))
VENDOR = uuid4()
STORE = uuid4()
CATEGORY = uuid4()


def invoice(**updates):
    base = {
        "id": uuid4(), "vendor_id": VENDOR, "store_id": STORE,
        "expense_category_id": CATEGORY, "expense_id": uuid4(),
        "issued_on": DAY, "start_date": DAY, "end_date": DAY + timedelta(days=30),
        "service_start": DAY, "service_end": DAY + timedelta(days=30),
        "reference": "ME-10556", "normalized": "me10556", "service_reference": "HVAC-27",
        "gross": D("600"), "credits": D("0"), "paid": D("0"), "service_amount": D("600"),
        "line_count": 1, "line_ids": [uuid4()], "order_ids": [], "purchase_line_ids": [],
        "fully_ordered": False, "line_signature": "1/600.00",
        "valid_payment": True, "adjustments": [], "allocations": [],
    }
    return {**base, **updates}


def allocations(*amounts):
    return [{"id": str(uuid4()), "payment_id": str(uuid4()),
             "paid_on": (DAY + timedelta(days=day)).isoformat(), "amount": str(amount)}
            for day, amount in enumerate(amounts)]


@pytest.mark.parametrize(("raw", "normalized", "subtype"), [
    ("ME 10556", "me10556", "duplicate_invoice_reference"),
    ("ME-10556A", "me10556a", "similar_invoice_reference"),
])
def test_exact_and_near_duplicate_bills_are_outstanding_not_cash(raw, normalized, subtype):
    original = invoice(paid=D(600), allocations=allocations(D(600)))
    duplicate = invoice(reference=raw, normalized=normalized)
    result = compare_invoice_records(original, duplicate, PERIOD, D(1))
    assert result.subtype == subtype
    assert result.status == Status.SUPPORTED
    assert [(x.classification, x.amount) for x in result.exposure] == [(Classification.OUTSTANDING, D(600))]


def test_recurring_and_separate_scopes_are_legitimate():
    original = invoice()
    next_period = invoice(start_date=DAY+timedelta(days=30), end_date=DAY+timedelta(days=60),
                          service_start=DAY+timedelta(days=30), service_end=DAY+timedelta(days=60))
    assert compare_invoice_records(original, next_period, PERIOD, D(1)).status == Status.LEGITIMATE
    assert compare_invoice_records(original, invoice(service_reference="HVAC-28"), PERIOD, D(1)).status == Status.LEGITIMATE


def test_credits_and_overlapping_services():
    original = invoice(paid=D(600), allocations=allocations(D(600)))
    corrected = invoice(credits=D(600))
    legit = compare_invoice_records(original, corrected, PERIOD, D(1))
    assert legit.status == Status.LEGITIMATE
    assert legit.root_cause_code == "credit_and_reissue"
    later = invoice(start_date=DAY+timedelta(days=10), service_start=DAY+timedelta(days=10),
                    end_date=DAY+timedelta(days=40), service_end=DAY+timedelta(days=40), credits=D(25))
    result = compare_invoice_records(original, later, PERIOD, D(1))
    assert result.exposure[0].amount == D(375)


def test_shared_reconciled_po_lines_and_ambiguous_reference():
    order_id, order_line = uuid4(), uuid4()
    common = {"expense_id": None, "order_ids": [order_id], "purchase_line_ids": [order_line], "fully_ordered": True}
    finding = compare_invoice_records(invoice(**common), invoice(**common), PERIOD, D(1))
    assert finding.root_cause_code == "duplicate_order_lines"
    assert finding.exposure[0].amount == D(600)
    ambiguous = compare_invoice_records(invoice(expense_id=None), invoice(expense_id=None), PERIOD, D(1))
    assert ambiguous.status == Status.INSUFFICIENT and not ambiguous.exposure


def test_installments_and_cash_overpayment():
    legitimate = analyze_payment_allocations(invoice(paid=D(600), allocations=allocations(D(250), D(350))), PERIOD, D(1))
    assert legitimate.status == Status.LEGITIMATE
    assert any(item.entity == "allocation" for item in legitimate.contradictory_evidence)
    excess = analyze_payment_allocations(invoice(paid=D(750), allocations=allocations(D(600), D(150))), PERIOD, D(1))
    assert excess.exposure[0].classification == Classification.LOSS
    assert excess.exposure[0].amount == D(150)


def priced_line(**updates):
    return {
        "line_id": uuid4(), "order_line_id": uuid4(), "order_id": uuid4(), "product_id": uuid4(),
        "vendor_id": VENDOR, "invoice_vendor_id": VENDOR, "product_vendor_id": VENDOR,
        "contract_id": uuid4(), "term_id": uuid4(), "term_count": 1, "invoice_line_uses": 1,
        "ordered_on": DAY, "quantity": 20, "ordered_quantity": 20,
        "term_start": DAY, "term_end": DAY + timedelta(days=40),
        "contract_start": DAY, "contract_end": DAY + timedelta(days=80),
        "exception_id": None, "unit_price": D(12), "volume_price": D(10), "volume_threshold": 20,
        "order_rate": D(10), "prior_unit_price": D(11), "billed_unit_price": D(13), **updates,
    }


def test_effective_rate_and_volume_boundary():
    assert applicable_rate(priced_line())[0] == D(10)
    assert applicable_rate(priced_line(quantity=19, ordered_quantity=19))[0] == D(12)
    assert applicable_rate(priced_line(ordered_on=DAY-timedelta(1)))[0] is None
    assert applicable_rate(priced_line(term_end=DAY))[0] is None
    assert applicable_rate(priced_line(term_count=2))[0] is None
    assert applicable_rate(priced_line(term_count=0))[0] is None


def test_amended_price_approved_exception_and_invalid_exception():
    authorized = compare_invoice_to_contract(invoice(gross=D(240)), [
        priced_line(billed_unit_price=D(12), quantity=19, ordered_quantity=19),
    ], D(1))
    assert authorized.status == Status.LEGITIMATE
    term = uuid4()
    row = priced_line(exception_id=uuid4(), term_id=term, exception_term_id=term,
                      approval_reference="APR-89", exception_rate=D(13),
                      exception_start=DAY, exception_end=DAY+timedelta(1))
    result = compare_invoice_to_contract(invoice(gross=D(260)), [row], D(1))
    assert result.status == Status.LEGITIMATE
    assert any(item.entity == "authorized_exception" for item in result.contradictory_evidence)
    assert applicable_rate({**row, "exception_end": DAY})[0] is None


def test_procurement_credit_and_partial_payment_reconcile():
    inv = invoice(gross=D(260), credits=D(15), paid=D(220))
    result = compare_invoice_to_contract(inv, [priced_line()], D(1))
    exposures = {entry.classification: entry for entry in result.exposure}
    assert exposures[Classification.LOSS].amount == D(20)
    assert exposures[Classification.OUTSTANDING].amount == D(25)
    assert exposures[Classification.LOSS].upper_bound == D(45)
    assert result.root_cause_code == "invoice_above_authorized_price"
    tier = compare_invoice_to_contract(invoice(gross=D(240)), [priced_line(billed_unit_price=D(12))], D(1))
    assert tier.root_cause_code == "missed_contract_tier"
    corrected = compare_invoice_to_contract(invoice(gross=D(260), credits=D(60)), [priced_line()], D(1))
    assert corrected.status == Status.LEGITIMATE and not corrected.exposure
    assert split_paid_excess(D(100), D(10), D(900), D(450), line_attribution_known=False) == (
        D(90), D(45), D(0), D(90),
    )


def test_contribution_and_returns_timing_inputs():
    result = contribution(10, D(1000), D(100), D(90), D(520), D(52), D(40))
    assert (result.net_sales, result.recognized_cogs, result.contribution_profit, result.margin_pct) == (
        D(810), D(468), D(302), D("37.28"),
    )
    assert contribution(0, D(0), D(0), D(90), D(0), D(52), D(0)).margin_pct is None
    assert contribution(0, D(0), D(0), D(0), D(0), D(0), D(0)).margin_pct is None


def sale(**updates):
    return {
        "id": uuid4(), "product_id": CATEGORY, "store_id": STORE, "sold_on": DAY, "quantity": 10,
        "gross": D(100), "discount": D(80), "stacked_discount": D(15), "recognized_cogs": D(55),
        "refund": None, "recovered_cogs": None, "promotion_id": uuid4(), "promo_product_id": CATEGORY,
        "promo_start": DAY, "promo_end": DAY+timedelta(1), "approval_reference": "PROMO-A",
        "authorized_unit_discount": D(7), "stacking_allowed": False,
        "fulfillment_id": uuid4(), "service_level": "standard", "cost": D(20), "approved_cost": D(14),
        "peer_count": None, **updates,
    }


def test_margin_discount_stacking_and_fulfillment_are_separate_variances():
    disposition = list(analyze_margin_row(sale(), D(1)))
    assert [(x[1], x[2], x[5]) for x in disposition] == [
        (Status.SUPPORTED, "discount_stacking", D(15)),
        (Status.SUPPORTED, "fulfillment_above_authorization", D(6)),
    ]


def test_approved_loss_leader_and_peer_signal_do_not_create_opportunity():
    disposition = list(analyze_margin_row(sale(authorized_unit_discount=D(8), stacking_allowed=True,
                                               approved_cost=D(20), peer_count=9, q1=D("1.1"), q3=D("1.2")), D(1)))
    assert [item[1] for item in disposition] == [Status.LEGITIMATE, Status.INSUFFICIENT]
    assert all(item[5] == 0 for item in disposition)


def test_reconcilable_variance_bridges():
    a = {"A": dict(units=10, gross=D(100), discount=D(10), cogs=D(50), fulfillment=D(10), refunds=D(8), returned=D(5))}
    b = {"A": dict(units=20, gross=D(240), discount=D(10), cogs=D(120), fulfillment=D(20), refunds=D(0), returned=D(0)),
         "B": dict(units=5, gross=D(100), discount=D(0), cogs=D(50), fulfillment=D(0), refunds=D(0), returned=D(0))}
    result = margin_bridge(a, b)
    assert result.previous == D(27) and result.current == D(140)
    assert result.change == D(113)
    assert sum(result.components.values()) == result.change
    assert result.components["selling_prices"] == D(40)
    assert result.components["new_or_unmatched"] == D(50)
    result = procurement_bridge(
        {"A": {"units": 10, "billed": D(100), "authorized": D(100), "credits": D(10)}},
        {"A": {"units": 20, "billed": D(260), "authorized": D(240), "credits": D(15)}},
    )
    assert result.change == D(155) == sum(result.components.values())
    assert result.components["authorized_rate_change"] == D(40)
    assert result.components["unexplained_billed_rate_change"] == D(20)


def scenario(**kwargs):
    return Scenario(**{
        "name": "base", "recovery_rate": D(".8"), "future_realization_rate": D(".5"),
        "implementation_cost": D(300), "annual_operating_cost": D(120),
        "delay_months": 3, "recovery_month": 2, **kwargs,
    })


def test_financial_scenario_excludes_historical_loss_and_respects_delay():
    recurring = Recurrence(observed_excess=D(120), observed_eligible_units=12, future_eligible_units_per_year=120,
                           independent_observed_periods=2, remaining_contract_months=24, comparable_volume_basis="Dated service cohorts")
    result = model_opportunity(D(500), scenario(), recurring)
    components = {entry.classification: entry.amount for entry in result.estimates}
    assert components[Classification.RECOVERY] == D(400)
    assert components[Classification.FIRST_YEAR] == D(460)
    assert components[Classification.STEADY] == D(480)
    assert Classification.LOSS not in components and Classification.REALIZED not in components
    assert result.payback_months == 4
    assert result.roi_pct == D("153.33")
    with pytest.raises(ValueError):
        model_opportunity(D(500), scenario(), recurring, one_time_obligation=True)


def test_financial_precision_and_roi_edge_cases():
    assert money(D("2.105")) == D("2.11")
    assert relative_pct(D(900), D(".01")) is None
    assert model_opportunity(D(0), scenario()).payback_months is None
    assert model_opportunity(D(500), scenario(implementation_cost=D(0))).roi_pct is None
    assert model_opportunity(D(500), scenario(recovery_month=14)).estimates[2].amount == D(-390)


def test_overlap_identity_and_aggregation():
    bill = invoice(paid=D(800), allocations=allocations(D(600), D(200)))
    output = analyze_payment_allocations(bill, PERIOD, D(1))
    repeated = analyze_payment_allocations(bill, PERIOD, D(1))
    assert output.finding_id == repeated.finding_id
    items, counts = deduplicate([output, repeated])
    assert len(items) == 1 and sum(counts.values()) == 1
    totals, skipped = financial_totals([output, repeated])
    assert skipped == 1 and totals[Classification.LOSS] == D(200)


def test_input_bounds_including_negative_money_and_reversed_dates():
    for scope in ({"limit_per_status": 101}, {"materiality": "-1"},
                  {"period": {"start": "2024-02-01", "end": "2024-01-01"}},
                  {"entities": {"vendors": [str(uuid4()) for _ in range(31)]}}):
        with pytest.raises(ValidationError):
            AnalysisRequest.model_validate({"scope": scope})


def test_evaluation_matching_and_labeled_rates():
    from types import SimpleNamespace

    bill = invoice(paid=D(800), allocations=allocations(D(600), D(200)))
    finding = analyze_payment_allocations(bill, PERIOD, D(1))
    cases = {
        "yes": dict(genuine=True, subtype="duplicate_payment", category="expense", start_date="2024-02-01",
                    end_date_exclusive="2024-02-09", affected_records={"invoice": [str(bill["id"])]}),
        "no": dict(genuine=False, subtype="installments", category="expense", start_date="2024-02-01",
                   end_date_exclusive="2024-02-09", affected_records={"invoice": [str(uuid4())]}),
        "miss": dict(genuine=True, subtype="other", category="expense", start_date="2024-02-01",
                     end_date_exclusive="2024-02-09", affected_records={"invoice": [str(uuid4())]}),
    }
    matched, unmatched, ambiguous = match(SimpleNamespace(findings=[finding]), cases)
    assert set(matched) == {"yes"} and not unmatched and not ambiguous
    assert classify(cases, set(matched))["recall"] == 0.5
    assert classify(cases, {"yes", "no"})["precision"] == 0.5
    assert classify(cases, {"yes", "no"})["false_positive_rate"] == 1
