"""Reload business facts by economic key. Arithmetic is shared with discovery."""

from collections import defaultdict
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select

from app.analytics.contracts import Status
from app.analytics.data import MARGIN_SQL, invoice_states, params, select_rows
from app.analytics.expense import analyze_payment_allocations, compare_invoice_records
from app.analytics.margin import margin_findings
from app.analytics.procurement import compare_invoice_to_contract, procurement_obligations
from app.enterprise_schema_v1 import metadata


def amounts(finding):
    result = defaultdict(Decimal)
    if finding:
        for entry in finding.exposure:
            result[entry.classification.value] += entry.amount
    return dict(result)


def evidence_ids(finding):
    return {(item.entity, item.record_id) for item in (*finding.supporting_evidence, *finding.contradictory_evidence)}


def valid_references(db, references):
    groups = defaultdict(set)
    for name, identifier in references:
        if name not in {"invoice","expense","allocation","adjustment","invoice_line","purchase_line",
                        "term","authorized_exception","sale","promotion","fulfillment","refund"}:
            return False
        groups[name].add(identifier)
    for name, ids in groups.items():
        table = metadata.tables["enterprise."+name]
        if set(db.scalars(select(table.c.id).where(table.c.id.in_(ids)))) != ids:
            return False
    return True


def source_keys(candidate):
    keys = defaultdict(list)
    for token in candidate.exposure_ids:
        kind, raw = token.split(":", 1)
        keys[kind].append(UUID(raw))
    return keys


def reconstruct(db, candidate, period, scope):
    keys = source_keys(candidate)
    if candidate.category == "expense":
        rows = list(invoice_states(db, keys["invoice"], period).values())
        if len(rows) != len(keys["invoice"]) or scope.entities.products:
            return None
        if any((scope.entities.vendors and r["vendor_id"] not in scope.entities.vendors)
               or (scope.entities.stores and r["store_id"] not in scope.entities.stores) for r in rows):
            return None
        if len(rows) == 1 and rows[0]["allocations"] and candidate.subtype == "payment_allocation":
            return analyze_payment_allocations(rows[0], period, Decimal(0))
        if len(rows) == 2:
            return compare_invoice_records(*rows, period, Decimal(0))
    elif candidate.category == "procurement" and len(keys["invoice"]) == 1 and not scope.entities.stores:
        invoice = invoice_states(db, keys["invoice"], period).get(keys["invoice"][0])
        if invoice and 0 < invoice["line_count"] <= 50:
            rows = procurement_obligations(db, period, scope, keys["invoice"])
            if len(rows) == invoice["line_count"]:
                return compare_invoice_to_contract(invoice, rows, Decimal(0))
    elif candidate.category == "margin":
        # Keep authoritative joins, period predicates and entity fences. Remove screening criteria.
        sql = MARGIN_SQL.split("  AND (s.discount>")[0]
        sql += " AND (s.id = ANY(CAST(:sales AS uuid[])) OR f.id = ANY(CAST(:fulfillments AS uuid[])))"
        rows = select_rows(db, sql, {**params(period,scope.entities),"sales":keys["sale"],
                                     "fulfillments":keys["fulfillment"]})
        for finding in margin_findings(rows, scope.model_copy(update={"materiality":Decimal(0)})):
            if finding.subtype == candidate.subtype and set(finding.exposure_ids)==set(candidate.exposure_ids):
                return finding
    return None


def judge(candidate, fresh, refs_valid):
    if not refs_valid:
        return "rejected", "A cited source record is invalid or unrelated to the reconstructed event."
    if fresh is None or fresh.status == Status.INSUFFICIENT:
        return "insufficient_evidence", "The scoped source records do not establish this financial exposure."
    if fresh.status != Status.SUPPORTED:
        return "rejected", "Source records support a legitimate transaction or corrected obligation."
    if set(candidate.entity_ids)!=set(fresh.entity_ids) or set(candidate.exposure_ids)!=set(fresh.exposure_ids):
        return "rejected", "The stated entities or economic event do not match the source calculation."
    original, revised = amounts(candidate), amounts(fresh)
    if set(original) != set(revised) or any(abs(original[k]-revised[k]) > Decimal("0.01") for k in revised):
        return "rejected", "The candidate classification or amount differs materially from the reconstruction."
    if fresh.unresolved_questions or any(x.lower_bound != x.upper_bound for x in fresh.exposure):
        return "verified_with_limitations", "Reconstruction supports the exposure at the reporting cutoff. See the recorded limitations."
    return "verified", "The source calculation and financial classification reconcile."
