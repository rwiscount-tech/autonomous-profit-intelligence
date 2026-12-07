from datetime import date, timedelta
from difflib import SequenceMatcher
from uuid import UUID

from .contracts import Category, Classification, Period, Status
from .data import PAIR_SQL, PAYMENT_SIGNALS_SQL, PROBE_LIMIT, invoice_states, params, select_rows
from .evidence import finding, reference
from .finance import ZERO, exposure, money


def invoice_period(row):
    return Period(start=row["start_date"], end=row["end_date"])


def invoice_evidence(row, operation, *, legitimate=False):
    period = invoice_period(row)
    result = [reference("invoice", row["id"], period, "Payable and recorded settlement", operation, {
        "reference": row["reference"], "issued_on": row["issued_on"], "gross_lines": row["gross"],
        "credits_as_of_cutoff": row["credits"], "net_payable": row["gross"] - row["credits"],
        "allocated_cash": row["paid"], "invoice_line_ids": ", ".join(map(str, row["line_ids"])),
        "purchase_order_ids": ", ".join(map(str, row["order_ids"])),
        "purchase_line_ids": ", ".join(map(str, row["purchase_line_ids"])),
    }, contradicts=legitimate)]
    if row["expense_id"]:
        result.append(reference(
            "expense", row["expense_id"], Period(start=row["service_start"], end=row["service_end"]),
            "Recorded store and service scope", operation, {
                "service_reference": row["service_reference"], "scope_store_id": row["store_id"],
                "category_id": row["expense_category_id"], "billed_amount": row["service_amount"],
            }, contradicts=legitimate,
        ))
    for entry in row["adjustments"][:3]:
        result.append(reference("adjustment", UUID(entry["id"]), period, "Posted credit or rebate",
                                operation, entry, contradicts=True))
    for entry in row["allocations"][:5]:
        result.append(reference("allocation", UUID(entry["id"]), period, "Cash applied to the obligation",
                                operation, entry, contradicts=legitimate))
    return result


def analyze_payment_allocations(row, period, threshold):
    net = row["gross"] - row["credits"]
    difference = row["paid"] - net
    ids = (f"invoice:{row['id']}",)
    status = Status.SUPPORTED if difference > ZERO and difference >= threshold else Status.LEGITIMATE
    if not row["valid_payment"] or net < ZERO or not row["line_count"]:
        status = Status.INSUFFICIENT
    elif ZERO < difference < threshold:
        return None
    code, reason = {
        Status.SUPPORTED: ("cash_above_payable", "Recorded allocations exceed the net payable."),
        Status.LEGITIMATE: ("installment_settlement", "Allocated installments remain within the net payable."),
        Status.INSUFFICIENT: ("unreconciled_payable", "The payable or recorded cash attribution is incomplete."),
    }[status]
    amounts = (exposure(Classification.LOSS, difference, ids),) if status == Status.SUPPORTED else ()
    days = [date.fromisoformat(item["paid_on"]) for item in row["allocations"]]
    window = Period(start=max(period.start, min(days)),
                    end=min(period.end, max(days) + timedelta(days=1)))
    return finding(
        Category.EXPENSE, "payment_allocation", status, window, [row["vendor_id"]],
        row["paid"], net, threshold, code, reason, "Cash allocations less billed line extensions net of posted credits.",
        invoice_evidence(row, "payment_allocation", legitimate=status == Status.LEGITIMATE), ids, amounts,
        assumptions=("Posted credits reduce the payable. The schema does not establish subsequent cash recovery.",),
        questions=("Was the excess refunded through a channel outside the available records?",) if amounts else (),
        next_steps=("Trace settlement to the supplier's statement and check subsequent refund records.",) if amounts else (),
    )


def compare_invoice_records(a, b, period, threshold):
    same_reference = bool(a["normalized"]) and a["normalized"] == b["normalized"]
    similar_reference = min(len(a["normalized"]), len(b["normalized"])) >= 6 and SequenceMatcher(
        None, a["normalized"], b["normalized"], autojunk=False
    ).ratio() >= 0.86
    same_service = bool(a["expense_id"] and b["expense_id"]) and all(
        a[key] == b[key] for key in ("vendor_id", "store_id", "service_reference", "expense_category_id")
    )
    separate_services = bool(a["expense_id"] and b["expense_id"]) and not same_service
    shared_order_lines = bool(a["purchase_line_ids"]) and set(a["purchase_line_ids"]) == set(b["purchase_line_ids"])
    distinct_orders = bool(a["order_ids"] and b["order_ids"]) and not set(a["order_ids"]) & set(b["order_ids"])
    same_lines = bool(a["line_signature"]) and a["line_signature"] == b["line_signature"]

    duplicated_order = shared_order_lines and same_lines and a["fully_ordered"] and b["fully_ordered"]
    if not (same_service or same_reference or similar_reference and same_lines or duplicated_order):
        return None
    subtype = ("duplicate_invoice_reference" if same_reference else
               "similar_invoice_reference" if similar_reference else "duplicate_order_charge" if duplicated_order
               else "recurring_service_overlap")
    first, second = sorted((a, b), key=lambda row: (
        row["start_date"], row["issued_on"], -row["paid"], row["credits"], row["id"]
    ))
    overlap_start = max(first["service_start"] or first["start_date"], second["service_start"] or second["start_date"])
    overlap_end = min(first["service_end"] or first["end_date"], second["service_end"] or second["end_date"])
    days = max(0, (overlap_end - overlap_start).days)
    span = ((second["service_end"] or second["end_date"]) - (second["service_start"] or second["start_date"])).days
    window = Period(start=min(first["start_date"], second["start_date"]),
                    end=max(first["end_date"], second["end_date"]))
    ids = tuple(f"invoice:{row['id']}" for row in (first, second))
    observed = second["gross"]
    expected = observed
    classified = ()
    if not a["valid_payment"] or not b["valid_payment"] or not a["line_count"] or not b["line_count"]:
        status, code, reason = Status.INSUFFICIENT, "unreconciled_payable", "Required line or payment attribution is missing."
    elif separate_services or distinct_orders or same_service and days == 0:
        status, code, reason = Status.LEGITIMATE, "distinct_obligation", "Service scopes, service periods, or purchase orders establish separate obligations."
    elif any(row["gross"] > ZERO and row["credits"] >= row["gross"] and not row["paid"] for row in (first, second)):
        status, code, reason = Status.LEGITIMATE, "credit_and_reissue", "A full posted credit cancels one apparent payable with no recorded cash against it."
    elif duplicated_order or (same_service and days and span
                              and first["service_amount"] == first["gross"]
                              and second["service_amount"] == second["gross"]):
        gross_excess = second["gross"] if duplicated_order else money(second["service_amount"] * days / span)
        net_excess = max(ZERO, gross_excess - second["credits"])
        expected = observed - net_excess
        if net_excess <= ZERO:
            status, code, reason = Status.LEGITIMATE, "credited_overlap", "Posted credits cover the measured service overlap."
        elif net_excess < threshold:
            return None
        else:
            status = Status.SUPPORTED
            code = "duplicate_order_lines" if duplicated_order else "duplicate_service_scope"
            reason = ("Both invoices extend the same ordered quantities and line rates."
                      if duplicated_order else "Two invoices charge the same recorded service scope for overlapping days.")
            payable = max(ZERO, second["gross"] - second["credits"])
            applied = min(second["paid"], payable)
            paid_excess = max(ZERO, applied - (payable - net_excess))
            unpaid_excess = net_excess - paid_excess
            classified = tuple(
                exposure(label, amount, ids, lower, upper)
                for label, amount, lower, upper in (
                    (Classification.LOSS, paid_excess, paid_excess, min(applied, net_excess)),
                    (Classification.OUTSTANDING, unpaid_excess, max(ZERO, net_excess - applied), unpaid_excess),
                ) if amount or upper
            )
    else:
        status, code, reason = Status.INSUFFICIENT, "ambiguous_invoice_match", (
            "Reference similarity needs independent obligation, service, or correction evidence."
            if not shared_order_lines else "Line attribution needs reconciliation."
        )
    evidence = invoice_evidence(first, subtype, legitimate=status == Status.LEGITIMATE)
    evidence.extend(invoice_evidence(second, subtype, legitimate=status == Status.LEGITIMATE))
    return finding(
        Category.EXPENSE, subtype, status, window, [a["vendor_id"]], observed, expected, threshold,
        code, reason, "Compare normalized references, line signatures, and authorized service scope. Measure overlapping days at the second invoice's daily rate, less credits.",
        evidence, ids, classified,
        assumptions=("The recorded service reference describes the same scoped service. Uniform accrual within the service period. Settlements cover valid obligations first.",),
        questions=("Was a second service delivery independently authorized?",) if status != Status.LEGITIMATE else (),
        next_steps=("Reconcile against service schedules and supplier documentation.",),
    )


def detect_expense(connection, period, scope):
    parameters = params(period, scope.entities)
    pairs = select_rows(connection, PAIR_SQL, parameters)
    payments = select_rows(connection, PAYMENT_SIGNALS_SQL, parameters)
    ids = {row["id"] for row in payments}
    ids.update(key for pair in pairs for key in (pair["first"], pair["second"]))
    invoices = invoice_states(connection, ids, period)
    results = [
        compare_invoice_records(invoices[pair["first"]], invoices[pair["second"]], period, scope.materiality)
        for pair in pairs[:PROBE_LIMIT]
    ]
    results.extend(analyze_payment_allocations(invoices[row["id"]], period, scope.materiality)
                   for row in payments[:PROBE_LIMIT])
    return [item for item in results if item is not None], len(pairs) > PROBE_LIMIT or len(payments) > PROBE_LIMIT
