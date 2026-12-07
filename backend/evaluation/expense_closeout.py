"""Read-only source reconciliation of the discrepant frozen Phase 7 expense events."""

import json
import os
import sys
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from uuid import UUID

from pydantic import SecretStr
from sqlalchemy import text

from app.config import Settings
from app.database import create_database_engine

CENT = Decimal("0.01")
ZERO = Decimal(0)
LOSS = "observed_historical_loss"
OPEN = "preventable_outstanding_payment"
LABELS = {"realized_cash_overpayment": LOSS, "unpaid_invoiced_exposure": OPEN}


def cents(amount):
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def read_invoice(db, identifier, cutoff):
    invoice = dict(db.execute(text("""
        SELECT i.id, i.reference, i.vendor_id, i.issued_on, i.total, e.service_reference,
               e.start_date, e.end_date, e.amount AS service_amount, e.store_id
        FROM enterprise.invoice i JOIN enterprise.expense e ON e.invoice_id=i.id
        WHERE i.id=:invoice
    """), {"invoice": identifier}).mappings().one())
    lines = [dict(row) for row in db.execute(text("""
        SELECT id, quantity, unit_price FROM enterprise.invoice_line WHERE invoice_id=:invoice ORDER BY id
    """), {"invoice": identifier}).mappings()]
    credits = [dict(row) for row in db.execute(text("""
        SELECT id, amount, posted_on FROM enterprise.adjustment
        WHERE invoice_id=:invoice AND posted_on<:cutoff ORDER BY posted_on,id
    """), {"invoice": identifier, "cutoff": cutoff}).mappings()]
    allocations = [dict(row) for row in db.execute(text("""
        SELECT a.id, a.amount, p.id AS payment_id, p.amount AS payment_amount, p.paid_on, p.vendor_id,
               (SELECT sum(x.amount) FROM enterprise.allocation x WHERE x.payment_id=p.id) AS allocated_all
        FROM enterprise.allocation a JOIN enterprise.payment p ON p.id=a.payment_id
        WHERE a.invoice_id=:invoice AND p.paid_on<:cutoff ORDER BY p.paid_on,a.id
    """), {"invoice": identifier, "cutoff": cutoff}).mappings()]
    gross = sum((row["quantity"] * row["unit_price"] for row in lines), ZERO)
    credited = -sum((row["amount"] for row in credits), ZERO)
    cash = sum((row["amount"] for row in allocations), ZERO)
    assert gross == invoice["service_amount"] and gross - credited == invoice["total"]
    assert all(row["vendor_id"] == invoice["vendor_id"] and row["paid_on"] >= invoice["issued_on"]
               and row["allocated_all"] <= row["payment_amount"] for row in allocations)
    return {**invoice, "gross": gross, "credits": credits, "credits_total": credited,
            "allocations": allocations, "cash": cash, "net_payable": gross - credited, "lines": lines}


def reconcile(db, case, capture, cutoff):
    invoice_ids = case["affected_records"]["invoice"]
    original, duplicate = (read_invoice(db, UUID(identifier), cutoff) for identifier in invoice_ids)
    assert all(original[key] == duplicate[key] for key in ("service_reference", "store_id", "vendor_id"))
    start = max(original["start_date"], duplicate["start_date"])
    end = min(original["end_date"], duplicate["end_date"])
    days = (end-start).days
    span = (duplicate["end_date"]-duplicate["start_date"]).days
    assert days > 0 and original["cash"] == original["net_payable"]
    gross_overlap = cents(duplicate["service_amount"] * days / span)
    excess = max(ZERO, gross_overlap - duplicate["credits_total"])
    undisputed = duplicate["net_payable"] - excess
    observed_cash = min(duplicate["cash"], duplicate["net_payable"])
    cash_low = max(ZERO, observed_cash - undisputed)
    cash_high = min(observed_cash, excess)
    reconstructed = {LOSS: cash_low, OPEN: excess - cash_low}
    frozen = {LABELS[item["classification"]]: Decimal(item["amount"]) for item in case["impact"]}
    economic_keys = {f"invoice:{identifier}" for identifier in invoice_ids}
    discovered = next(row for row in capture["baseline"]["findings"] if set(row["exposure_ids"]) == economic_keys)
    verified = next(row for row in capture["verifications"] if row["candidate_id"] == discovered["finding_id"])
    actual = {item["classification"]: Decimal(item["amount"]) for item in verified["recalculated"]["exposure"]}
    baseline = {item["classification"]: Decimal(item["amount"]) for item in discovered["exposure"]}
    assert baseline == actual == reconstructed
    for item in verified["recalculated"]["exposure"]:
        expected_bounds = (cash_low, cash_high) if item["classification"] == LOSS else (excess-cash_high, excess-cash_low)
        assert tuple(Decimal(item[key]) for key in ("lower_bound", "upper_bound")) == expected_bounds
    return {"case_id": case["case_id"], "opportunity_id": verified["opportunity_id"],
            "discovery_finding_id": discovered["finding_id"], "verification_id": verified["id"],
            "frozen": frozen, "verified": actual,
            "absolute_difference": {key: abs(frozen[key]-actual[key]) for key in frozen},
            "relative_difference": {key: abs(frozen[key]-actual[key])/frozen[key] for key in frozen},
            "source_cutoff_exclusive": cutoff, "overlap_days": days, "service_span_days": span,
            "gross_overlap": gross_overlap, "net_overlap_after_credits": excess,
            "undisputed_duplicate_balance": undisputed, "original_invoice": original, "duplicate_invoice": duplicate}


def main():
    settings = Settings()
    if settings.postgres_db != "profit_intelligence_phase7_final":
        raise ValueError("Use the preserved final Phase 7 database")
    reader = settings.model_copy(update={"postgres_user": "profit_reader",
                                          "postgres_password": SecretStr(os.environ["ENTERPRISE_READER_PASSWORD"])})
    capture = json.load(sys.stdin)
    fingerprint = capture["baseline"]["dataset_fingerprint"]
    if fingerprint != "cd4ec24af7f29a82ee639bdabf29b6f2ff002028f57ed79ecbcd4c21d1558803":
        raise ValueError("Expected the frozen Phase 7 capture")
    manifest = json.loads(Path(f"/evaluation/{fingerprint}.manifest.json").read_bytes())
    cutoff = date.fromisoformat(capture["baseline"]["reporting_period"]["end"])
    results = []
    with create_database_engine(reader).connect() as db:
        db.execute(text("SET TRANSACTION READ ONLY"))
        for case in manifest["cases"]:
            if case["category"] == "expense" and case["subtype"] == "recurring_expense" and case["genuine"]:
                result = reconcile(db, case, capture, cutoff)
                if any(result["absolute_difference"].values()):
                    results.append(result)
    assert len(results) == 2
    json.dump({"fingerprint": fingerprint, "cases": results}, sys.stdout, default=str, indent=2)


if __name__ == "__main__":
    main()
