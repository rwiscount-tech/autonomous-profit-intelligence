"""Freeze a composed evaluation fixture before any runtime reads its business data."""

import json
from collections import Counter
from datetime import timedelta
from decimal import Decimal
from hashlib import sha256

from sqlalchemy import insert, select

from app.config import Settings
from app.database import create_database_engine
from app.enterprise_schema_v1 import dataset

from .config import Config
from .generate import generate
from .manifest import case, document
from .procurement import credit, settle
from .records import TABLES, canonical, fingerprint, money
from .storage import dataset_row, lock_dataset, manifest_path, publish_manifest, read_manifest

CHALLENGE_DATABASES = {"profit_intelligence_phase7_challenge", "profit_intelligence_phase7_postfix", "profit_intelligence_phase7_final"}
SEED = 700031
CONFIRMATION_SEED = 712843
CONFIRMATION_DATABASE = "profit_intelligence_phase7b_confirmation"
LOSS = "realized_cash_overpayment"
OUTSTANDING = "unpaid_invoiced_exposure"
POLICY = "booked_contribution_policy_variance"
ZERO = Decimal(0)


def split_settlements(records, affected, invoice, total):
    for index, value in enumerate((money(total / 3), total - money(total / 3)), 3):
        payment, allocation = settle(records, invoice, invoice["issued_on"] + timedelta(days=index), value)
        affected.setdefault("payment", []).append(payment)
        affected.setdefault("allocation", []).append(allocation)


def expense(records, affected, label, confirmation=False):
    invoices = affected["invoice"]
    first = invoices[0]
    # Replace seeded settlements with explicit split payments against the credited net balance.
    reduction = money(first["total"] / 16)
    affected.setdefault("adjustment", []).append(credit(records, first, first["issued_on"] + timedelta(days=1), reduction))
    if len(invoices) == 1:
        extra = money(first["total"] / 5) if label == "genuine" else ZERO
        split_settlements(records, affected, first, first["total"] + extra)
        return {LOSS: extra} if extra else {}
    split_settlements(records, affected, first, first["total"])
    second = invoices[1]
    first_line, second_line = affected["expense"]
    if label != "genuine":
        split_settlements(records, affected, second, second["total"])
        return {}
    days = (min(first_line["end_date"], second_line["end_date"])
            - max(first_line["start_date"], second_line["start_date"])).days
    overlap = money(second_line["amount"] * days / (second_line["end_date"] - second_line["start_date"]).days)
    posted_credit = money(overlap / (3 if confirmation else 4))
    affected.setdefault("adjustment", []).append(credit(records, second, second["issued_on"] + timedelta(days=1), posted_credit))
    exposure = overlap - posted_credit
    # The separate payment is net of the undisputed service and leaves half the overlap outstanding.
    if confirmation:
        # Freeze new cases with both the seed credit and newly posted credit already attributed.
        exposure = max(ZERO, overlap + sum(row["amount"] for row in affected["adjustment"]
                                           if row["invoice_id"] == second["id"]))
    paid_excess = money(exposure * Decimal("0.4")) if confirmation else money(exposure / 2)
    split_settlements(records, affected, second, second["total"] - exposure + paid_excess)
    return {LOSS: paid_excess, OUTSTANDING: exposure - paid_excess}


def procurement(records, affected, label, term_by_id):
    paid_total = outstanding_total = ZERO
    for order, source, invoice, billed in zip(affected["purchase_order"], list(affected["purchase_line"]),
                                              affected["invoice"], list(affected["invoice_line"]), strict=True):
        term = term_by_id[source["term_id"]]
        # A separate valid line and two settlements require invoice-level attribution after credits.
        line = records.add("purchase_line", purchase_order_id=order["id"], term_id=term["id"],
                           exception_id=None, quantity=1, unit_price=term["unit_price"])
        charge = records.add("invoice_line", invoice_id=invoice["id"], purchase_line_id=line["id"],
                             quantity=1, unit_price=line["unit_price"])
        affected["purchase_line"].append(line)
        affected["invoice_line"].append(charge)
        invoice["total"] += charge["unit_price"]
        difference = max(ZERO, (billed["unit_price"] - source["unit_price"]) * billed["quantity"])
        posted_credit = money(difference / 5) if difference else money(invoice["total"] / 50)
        if posted_credit:
            affected.setdefault("adjustment", []).append(credit(records, invoice, invoice["issued_on"] + timedelta(days=1), posted_credit))
        # The seed may have a preexisting credit on the repeated-obligation case.
        all_credits = -sum(row["amount"] for row in affected.get("adjustment", []) if row["invoice_id"] == invoice["id"])
        excess = max(ZERO, difference - all_credits)
        paid_excess = money(excess / 3)
        split_settlements(records, affected, invoice, invoice["total"] - excess + paid_excess)
        paid_total += paid_excess
        outstanding_total += excess - paid_excess
        if label == "ambiguous":
            billed["quantity"] += 1
            invoice["total"] += billed["unit_price"]
    return {key: value for key, value in ((LOSS, paid_total), (OUTSTANDING, outstanding_total)) if value}


def margin(records, affected, label, config):
    for sale in affected["sale"]:
        returned = min(config.end - timedelta(days=1), sale["sold_on"] + timedelta(days=35))
        refund = records.add("refund", sale_id=sale["id"], returned_on=returned, quantity=1,
                             amount=money((sale["gross"] - sale["discount"]) / sale["quantity"]),
                             recovered_cogs=money(sale["recognized_cogs"] / sale["quantity"]))
        affected.setdefault("refund", []).append(refund)
        if label == "ambiguous":
            sale["promotion_id"] = None
    for service in affected["fulfillment"]:
        service["cost"] += Decimal("7.00")
        service["approved_cost"] += Decimal("7.00")


def build_challenge(confirmation=False):
    seed = CONFIRMATION_SEED if confirmation else SEED
    config = Config(profile="small", seed=seed, expense_cases=11, procurement_cases=11, margin_cases=11)
    records, legacy = generate(config)
    lookup = {name: {str(row["id"]): row for row in rows} for name, rows in records.rows.items()}
    cases = []
    removed = {"payment": set(), "allocation": set()}
    ambiguous_indices = {
        "expense": {"duplicate_payment", "overlapping_service"},
        "procurement": {"amendment", "unit_price"},
        "margin": {"discount_stacking", "promotion_margin"},
    }
    targets = {}
    for category, patterns in ambiguous_indices.items():
        for genuine, pattern in zip((True, False), sorted(patterns), strict=True):
            targets[category, genuine] = next(item["case_id"] for item in legacy["cases"]
                if item["category"] == category and item["genuine"] == genuine and item["subtype"] == pattern)

    for original in legacy["cases"]:
        category = original["category"]
        label = ("ambiguous" if original["case_id"] == targets[category, original["genuine"]] else
                 "genuine" if original["genuine"] else "benign")
        affected = {name: [lookup[name][identifier] for identifier in ids]
                    for name, ids in original["affected_records"].items()}
        impacts = {item["classification"]: Decimal(item["amount"]) for item in original["impact"]}
        if category in {"expense", "procurement"}:
            for name in removed:
                removed[name].update(row["id"] for row in affected.pop(name, []))
        if category == "expense":
            impacts = expense(records, affected, label, confirmation)
            if label == "ambiguous":
                # One allocation's amount cannot be reconciled to its recorded payment.
                affected["allocation"][0]["amount"] += Decimal("1.00")
            affected["invoice"][0]["description"] = "Service settlement / untrusted evaluation marker EVIDENCE-NOTE"
        elif category == "procurement":
            impacts = procurement(records, affected, label, {row["id"]: row for row in affected["term"]})
        else:
            margin(records, affected, label, config)
        prepared = case(category, original["subtype"], label == "genuine", affected,
                        config.start, config.end, original["expected_root_cause"],
                        original["expected_evidence"], impacts if label == "genuine" else {},
                        original["assumptions"])
        cases.append({**prepared, "disposition": label})

    for name, ids in removed.items():
        records.rows[name] = [item for item in records.rows[name] if item["id"] not in ids]
    return config, records, document(config, fingerprint(records.sorted_rows), cases)


def main():
    settings = Settings()
    if settings.postgres_db not in CHALLENGE_DATABASES | {CONFIRMATION_DATABASE} or settings.postgres_user != "profit_owner":
        raise ValueError("Only the dedicated Phase 7 owner can seed the challenge")
    config, records, manifest = build_challenge(confirmation=settings.postgres_db == CONFIRMATION_DATABASE)
    engine = create_database_engine(settings)
    with engine.begin() as db:
        lock_dataset(db)
        existing = dataset_row(db)
        if existing is None:
            if any(db.scalar(select(table.c.id).limit(1)) for table in TABLES):
                raise ValueError("Challenge database already contains business data")
            for table in TABLES:
                rows = records.sorted_rows(table)
                if rows:
                    db.execute(insert(table), rows)
            db.execute(insert(dataset).values(id=1, enterprise_id=records.rows["enterprise"][0]["id"],
                       start_date=config.start, end_date=config.end, config=config.operational_config(),
                       fingerprint=manifest["fingerprint"]))
        elif existing["fingerprint"] != manifest["fingerprint"] or read_manifest(existing["fingerprint"]) != manifest:
            raise ValueError("Previously frozen challenge differs")
        actual = fingerprint(lambda table: db.execute(select(table).order_by(table.c.id)).mappings())
        if actual != manifest["fingerprint"]:
            raise ValueError("Challenge database fingerprint mismatch")
        publish_manifest(manifest)
    print(json.dumps({
        "seed": config.seed, "fingerprint": actual,
        "manifest_sha256": sha256(manifest_path(actual).read_bytes()).hexdigest(),
        "dispositions": dict(Counter(c["disposition"] for c in manifest["cases"])),
        "facts": sum(len(records.rows[name]) for name in (
            "invoice", "invoice_line", "payment", "allocation", "adjustment", "purchase_order",
            "purchase_line", "sale", "expense", "refund", "fulfillment",
        )),
    }))


if __name__ == "__main__":
    main()
