from collections import defaultdict
from datetime import timedelta

from .contracts import Category, Classification, Period, Status
from .data import PROCUREMENT_SOURCE_SQL, PROCUREMENT_SQL, PROBE_LIMIT, invoice_states, params, select_rows
from .evidence import finding, reference
from .expense import invoice_evidence
from .finance import ZERO, exposure, split_paid_excess


def applicable_rate(row):
    if row["term_count"] != 1 or row["invoice_line_uses"] != 1 or (
        row["vendor_id"] != row["invoice_vendor_id"] or row["vendor_id"] != row["product_vendor_id"]
        or row["quantity"] != row["ordered_quantity"]
    ):
        return None, "ambiguous_contract_scope"
    ordered_on = row["ordered_on"]
    if not (row["term_start"] <= ordered_on < row["term_end"]
            and row["contract_start"] <= ordered_on < row["contract_end"]):
        return None, "contract_outside_order_date"
    if row["exception_id"]:
        if not (row["exception_term_id"] == row["term_id"]
                and row["exception_start"] <= ordered_on < row["exception_end"]
                and row["approval_reference"]):
            return None, "invalid_authorization"
        return row["exception_rate"], "approved_exception"
    if row["ordered_quantity"] >= row["volume_threshold"]:
        return row["volume_price"], "volume_tier"
    return row["unit_price"], "effective_rate"


def pricing_evidence(row, period, rate, code, legitimate):
    evidence = [
        reference("invoice_line", row["line_id"], period, "Billed quantity and unit rate", "contract_comparison", {
            "quantity": row["quantity"], "billed_unit_price": row["billed_unit_price"],
            "applicable_unit_price": rate, "billed_extension": row["billed_unit_price"] * row["quantity"],
            "applicable_extension": rate * row["quantity"] if rate is not None else None,
        }, contradicts=legitimate),
        reference("purchase_line", row["order_line_id"], period, "Ordered quantity and referenced authorization",
                  "contract_comparison", {
            "order_id": row["order_id"], "ordered_on": row["ordered_on"], "quantity": row["ordered_quantity"],
            "order_unit_rate": row["order_rate"], "exception_id": row["exception_id"],
            "effective_term_count": row["term_count"], "invoice_line_uses": row["invoice_line_uses"],
        }, contradicts=legitimate),
    ]
    if row["term_id"]:
        evidence.append(reference(
            "term", row["term_id"], Period(start=row["term_start"], end=row["term_end"]),
            "Order-date contractual terms and quantity tier", "contract_comparison", {
                "contract_id": row["contract_id"], "standard_unit_rate": row["unit_price"],
                "volume_threshold": row["volume_threshold"], "volume_unit_rate": row["volume_price"],
                "prior_unit_rate": row["prior_unit_price"], "pricing_basis": code,
            }, contradicts=legitimate,
        ))
    if code == "approved_exception":
        evidence.append(reference(
            "authorized_exception", row["exception_id"],
            Period(start=row["exception_start"], end=row["exception_end"]),
            "Time-bounded pricing approval", "contract_comparison", {
                "reference": row["approval_reference"], "approved_unit_rate": row["exception_rate"],
            }, contradicts=legitimate,
        ))
    return evidence


def compare_invoice_to_contract(invoice, rows, threshold):
    period = Period(start=invoice["issued_on"], end=invoice["issued_on"] + timedelta(days=1))
    ids = tuple([f"invoice:{invoice['id']}"] + [f"invoice_line:{row['line_id']}" for row in rows])
    comparative = [(row, *applicable_rate(row)) for row in rows]
    unsupported = [row for row, rate, _ in comparative if rate is None]
    priced = [(row, rate, code) for row, rate, code in comparative if rate is not None]
    gross = sum((max(ZERO, (row["billed_unit_price"] - rate) * row["quantity"])
                 for row, rate, _ in priced), ZERO)
    excess, paid_estimate, paid_low, paid_high = split_paid_excess(
        gross, invoice["credits"], max(ZERO, invoice["gross"] - invoice["credits"]), invoice["paid"],
        line_attribution_known=invoice["line_count"] == 1,
    )
    paid = paid_low
    missed_tier = any(code == "volume_tier" and rate < row["billed_unit_price"] == row["unit_price"]
                      for row, rate, code in priced)
    if unsupported or not invoice["valid_payment"] or len(rows) != invoice["line_count"] or len(rows) > 50:
        status, code, reason = Status.INSUFFICIENT, "unresolved_contract", "The effective authorization, ordered quantity, or settlement attribution is ambiguous."
    elif excess > ZERO and excess >= threshold:
        status = Status.SUPPORTED
        code = "missed_contract_tier" if missed_tier else "invoice_above_authorized_price"
        reason = "The invoiced unit price exceeds the effective contractual charge after credits."
    elif excess > ZERO:
        return None
    else:
        status = Status.LEGITIMATE
        code = ("credited_price_difference" if gross else "authorized_contract_rate")
        reason = ("Posted credits cover the observed price variance." if gross else
                  "The billed amount is within the effective base rate, tier, or approved exception.")
    amounts = ()
    if status == Status.SUPPORTED:
        amounts = tuple(
            exposure(label, value, ids, lower, upper) for label, value, lower, upper in (
                (Classification.LOSS, paid, paid_low, paid_high),
                (Classification.OUTSTANDING, excess - paid, excess - paid_high, excess - paid_low),
            ) if value or upper
        )
    evidence = invoice_evidence(invoice, "contract_comparison", legitimate=status == Status.LEGITIMATE)
    for row, rate, pricing_code in comparative[:4]:
        evidence.extend(pricing_evidence(row, period, rate, pricing_code, status == Status.LEGITIMATE))
    evidence[0].fields.update({
        "gross_contract_excess": str(gross), "contract_excess_after_credits": str(excess),
        "paid_excess_proportional_estimate": str(paid_estimate), "paid_excess_lower": str(paid_low),
        "paid_excess_upper": str(paid_high),
    })
    return finding(
        Category.PROCUREMENT, "volume_tier_compliance" if missed_tier else "invoice_price_compliance",
        status, period, [invoice["vendor_id"], *(row["product_id"] for row in rows)],
        gross, invoice["credits"], threshold, code, reason,
        "Extend positive line-rate differences over eligible quantities, reduce by posted invoice credits, and bound paid vs outstanding attribution.",
        evidence, ids, amounts,
        assumptions=("Effective terms use the order date and per-order-line quantity. Credits are applied first to disputed excess, conservatively.",
                     "Amounts use the lower cash attribution bound and complementary upper outstanding bound. A multi-line proportional estimate is shown separately in evidence."),
        questions=("Do supplier records identify which charge the adjustment or payment settled?",) if amounts else (),
        next_steps=("Confirm disputed amounts and review merchant documentation before seeking recovery.",),
    )


def procurement_obligations(connection, period, scope, identifiers):
    sql = PROCUREMENT_SOURCE_SQL + " AND i.id = ANY(:target_ids) ORDER BY i.id, il.id"
    return select_rows(connection, sql, {**params(period, scope.entities), "target_ids": list(identifiers)})


def detect_procurement(connection, period, scope):
    rows = select_rows(connection, PROCUREMENT_SQL, params(period, scope.entities))
    groups = defaultdict(list)
    for row in rows[:PROBE_LIMIT]:
        groups[row["invoice_id"]].append(row)
    invoices = invoice_states(connection, groups.keys(), period)
    incomplete = {identifier for identifier, group in groups.items()
                  if len(group) < invoices[identifier]["line_count"] <= 50}
    if incomplete:
        for identifier in incomplete:
            groups[identifier].clear()
        for row in procurement_obligations(connection, period, scope, incomplete):
            groups[row["invoice_id"]].append(row)
    results = [compare_invoice_to_contract(invoices[identifier], group, scope.materiality)
               for identifier, group in groups.items() if group]
    return [item for item in results if item is not None], len(rows) > PROBE_LIMIT
