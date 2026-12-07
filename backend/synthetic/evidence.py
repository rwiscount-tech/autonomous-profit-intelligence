from datetime import date
from decimal import Decimal
from hashlib import sha256
from uuid import UUID

from sqlalchemy import func, select

from app.enterprise_schema_v1 import allocation, metadata

from .records import canonical, money


def rows_by_id(connection, affected):
    records = {}
    for name, ids in affected.items():
        table = metadata.tables[f"enterprise.{name}"]
        keys = [UUID(value) for value in ids]
        rows = {row["id"]: row for row in connection.execute(
            select(table).where(table.c.id.in_(keys))
        ).mappings()}
        if len(rows) != len(keys):
            raise ValueError(f"Manifest references missing or duplicate {name} records")
        records[name] = [rows[key] for key in keys]
    return records


def settled(connection, invoice_id):
    return connection.scalar(select(func.coalesce(func.sum(allocation.c.amount), 0))
                             .where(allocation.c.invoice_id == invoice_id))


def expense_impact(connection, rows):
    invoices = rows["invoice"]
    if len(invoices) == 1:
        invoice = invoices[0]
        cash = max(Decimal(0), settled(connection, invoice["id"]) - invoice["total"])
        return {"realized_cash_overpayment": cash} if cash else {}
    first, second = rows["expense"]
    overlap = (min(first["end_date"], second["end_date"])
               - max(first["start_date"], second["start_date"])).days
    same_service = all(first[key] == second[key] for key in ("service_reference", "vendor_id", "store_id"))
    if not same_service or overlap <= 0:
        return {}
    invoice = invoices[1]
    excess = money(second["amount"] * overlap / (second["end_date"] - second["start_date"]).days)
    excess -= second["amount"] - invoice["total"]
    if settled(connection, invoice["id"]) or excess <= 0:
        raise ValueError("Duplicate expense case must retain an unpaid exposure")
    return {"unpaid_invoiced_exposure": excess}


def procurement_impact(connection, rows):
    cash = unpaid = Decimal(0)
    terms = {row["id"]: row for row in rows["term"]}
    exceptions = {row["id"]: row for row in rows.get("authorized_exception", [])}
    for order, po_line, invoice, line in zip(
        rows["purchase_order"], rows["purchase_line"], rows["invoice"], rows["invoice_line"], strict=True
    ):
        term = terms[po_line["term_id"]]
        quantity = po_line["quantity"]
        rate = term["volume_price"] if quantity >= term["volume_threshold"] else term["unit_price"]
        if po_line["exception_id"]:
            rate = exceptions[po_line["exception_id"]]["unit_price"]
        if (not term["start_date"] <= order["ordered_on"] < term["end_date"]
                or line["invoice_id"] != invoice["id"] or line["purchase_line_id"] != po_line["id"]
                or po_line["purchase_order_id"] != order["id"]):
            raise ValueError("Procurement manifest evidence does not link")
        authorized_amount = rate * quantity
        paid = settled(connection, invoice["id"])
        excess = max(Decimal(0), invoice["total"] - authorized_amount)
        paid_excess = min(excess, max(Decimal(0), paid - authorized_amount))
        cash += paid_excess
        unpaid += excess - paid_excess
    return {key: amount for key, amount in (
        ("realized_cash_overpayment", cash), ("unpaid_invoiced_exposure", unpaid)
    ) if amount}


def margin_impact(rows):
    promotions = {row["id"]: row for row in rows.get("promotion", [])}
    shipments = {row["sale_id"]: row for row in rows["fulfillment"]}
    impact = Decimal(0)
    for sale in rows["sale"]:
        fulfillment = shipments[sale["id"]]
        if sale["promotion_id"]:
            promotion = promotions[sale["promotion_id"]]
            cap_variance = sale["discount"] - promotion["authorized_unit_discount"] * sale["quantity"]
            stack_variance = sale["stacked_discount"] if not promotion["stacking_allowed"] else Decimal(0)
            impact += max(Decimal(0), cap_variance, stack_variance)
        impact += max(Decimal(0), fulfillment["cost"] - fulfillment["approved_cost"])
    return {"booked_contribution_policy_variance": impact} if impact else {}


def validate_case(connection, case, config, seen_exposures):
    if not config.start <= date.fromisoformat(case["start_date"]) < date.fromisoformat(
        case["end_date_exclusive"]
    ) <= config.end:
        raise ValueError("Case period is outside the reporting window")
    affected = case["affected_records"]
    expected_id = sha256(canonical(affected)).hexdigest()[:24]
    exposures = {f"{name}:{identifier}" for name, values in affected.items()
                 if name in {"invoice", "sale", "fulfillment"} for identifier in values}
    if (expected_id != case["case_id"] or sorted(exposures) != case["exposure_ids"]
            or not exposures or exposures & seen_exposures):
        raise ValueError("Invalid or overlapping ground-truth exposures")
    seen_exposures.update(exposures)
    rows = rows_by_id(connection, affected)
    if case["category"] == "expense":
        impact = expense_impact(connection, rows)
    elif case["category"] == "procurement":
        impact = procurement_impact(connection, rows)
    else:
        impact = margin_impact(rows)
    expected = [{"classification": key, "amount": f"{amount:.2f}", "currency": "USD",
                 "measurement": "exact_under_documented_accounting_rule"}
                for key, amount in impact.items()]
    if bool(impact) != case["genuine"] or expected != case["impact"]:
        raise ValueError("Manifest impact or label is inconsistent with business records")
