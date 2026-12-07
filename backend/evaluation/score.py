"""Score already-produced analysis in the isolated evaluation context."""

import json
import re
import sys
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from statistics import mean
from time import perf_counter

from app.analytics.contracts import Classification, Result, Status
from app.analytics.finance import ZERO, money

CASE_ENTITIES = {
    "expense": {"invoice", "expense", "payment", "allocation"},
    "procurement": {"invoice", "invoice_line", "purchase_line"},
    "margin": {"sale", "fulfillment"},
}
CLASSIFICATIONS = {
    "realized_cash_overpayment": Classification.LOSS,
    "unpaid_invoiced_exposure": Classification.OUTSTANDING,
    "booked_contribution_policy_variance": Classification.POLICY,
}


def rate(top, bottom):
    return round(top / bottom, 6) if bottom else None


def classify(truth, positive):
    genuine = {key for key, case in truth.items() if case["genuine"]}
    benign = set(truth) - genuine
    tp, fp = genuine & positive, benign & positive
    fn, tn = genuine - positive, benign - positive
    return {
        "tp": len(tp), "fp": len(fp), "fn": len(fn), "tn": len(tn),
        "precision": rate(len(tp), len(tp) + len(fp)),
        "recall": rate(len(tp), len(genuine)),
        "false_positive_rate": rate(len(fp), len(benign)),
        "missed_subtypes": [truth[key]["subtype"] for key in sorted(fn)],
        "false_positive_subtypes": [truth[key]["subtype"] for key in sorted(fp)],
    }


def valid_case_records(case):
    return {f"{kind}:{identifier}" for kind, ids in case["affected_records"].items()
            if kind in CASE_ENTITIES[case["category"]] for identifier in ids}


def match(result, cases):
    lookup = defaultdict(set)
    for key, case in cases.items():
        for record in valid_case_records(case):
            lookup[case["category"], record].add(key)
    matched = defaultdict(list)
    unmatched = []
    ambiguous = []
    for finding in result.findings:
        direct = set(finding.exposure_ids)
        evidence = {f"{item.entity}:{item.record_id}" for item in (
            *finding.supporting_evidence, *finding.contradictory_evidence
        )}
        linked = set()
        for record in direct | evidence:
            linked |= lookup[finding.category, record]
        scores = {}
        for key in linked:
            case = cases[key]
            if finding.period.start.isoformat() < case["end_date_exclusive"] and case["start_date"] < finding.period.end.isoformat():
                records = valid_case_records(case)
                directional = sum(1 for field, values in case["affected_records"].items()
                                  if field in {"product", "vendor", "store"}
                                  for value in values if value in {str(item) for item in finding.entity_ids})
                scores[key] = (len(direct & records), len(evidence & records), directional)
        if not scores:
            unmatched.append(finding)
            continue
        best = max(scores.values())
        winners = [key for key, score in scores.items() if score == best]
        if len(winners) != 1:
            ambiguous.append(finding)
            continue
        matched[winners[0]].append(finding)
    return matched, unmatched, ambiguous


def accepted_roots(case):
    if case["category"] == "expense":
        if len(case["affected_records"].get("invoice", ())) == 1:
            return {"cash_above_payable"}
        return {"duplicate_service_scope", "duplicate_order_lines"}
    if case["category"] == "procurement":
        if case["subtype"] == "volume_tier":
            return {"missed_contract_tier"}
        return {"invoice_above_authorized_price", "missed_contract_tier"}
    if "promotion" not in case["affected_records"]:
        return {"fulfillment_above_authorization"}
    if case["subtype"] == "discount_stacking":
        return {"discount_stacking"}
    return {"discount_above_cap"}


def case_error(case, findings):
    expected = defaultdict(lambda: ZERO)
    actual = defaultdict(lambda: ZERO)
    for impact in case["impact"]:
        expected[CLASSIFICATIONS[impact["classification"]]] += Decimal(impact["amount"])
    used = set()
    for finding in sorted(findings, key=lambda item: (-sum((x.amount for x in item.exposure), ZERO), item.finding_id)):
        keys = set(finding.exposure_ids)
        if keys & used:
            continue
        used |= keys
        for item in finding.exposure:
            actual[item.classification] += item.amount
    return sum((abs(actual[key] - expected[key]) for key in set(actual) | set(expected)), ZERO)


def score(result, manifest):
    if result.dataset_fingerprint != manifest["fingerprint"]:
        raise ValueError("Analysis and evaluation fingerprints differ")
    truth = {case["case_id"]: case for case in manifest["cases"]
             if result.reporting_period.start.isoformat() <= case["start_date"]
             and result.reporting_period.end.isoformat() >= case["end_date_exclusive"]
             and case["category"] in result.domains}
    matched, unmatched, ambiguous = match(result, truth)
    supported = {key: [item for item in items if item.status == Status.SUPPORTED] for key, items in matched.items()}
    positive = {key for key, items in supported.items() if items}
    confirmed_benign = {key for key, items in matched.items() if any(item.status == Status.LEGITIMATE for item in items)
                        and key not in positive and not truth[key]["genuine"]}
    genuine = {key for key, case in truth.items() if case["genuine"]}
    tp = genuine & positive
    correct_roots = sum(all(item.root_cause_code in accepted_roots(truth[key]) for item in supported[key])
                        for key in tp)
    errors = [case_error(truth[key], supported.get(key, [])) for key in sorted(genuine)]
    matched_errors = [case_error(truth[key], supported[key]) for key in sorted(tp)]
    duplicate_count = sum(value.duplicate_candidates for value in result.domains.values())
    return {
        "fingerprint": result.dataset_fingerprint,
        "detection_stage": classify(truth, set(matched)),
        "candidate_stage": classify(truth, positive),
        "by_category": {category: {
            "detection": classify(subpopulation, set(matched)),
            "candidate": classify(subpopulation, positive),
        } for category in result.domains for subpopulation in [
            {key: case for key, case in truth.items() if case["category"] == category}
        ]},
        "labeled_cases": len(truth),
        "explicitly_cleared_benign": len(confirmed_benign),
        "unmatched_findings": len(unmatched),
        "unmatched_supported_candidates": sum(item.status == Status.SUPPORTED for item in unmatched),
        "ambiguous_findings": len(ambiguous),
        "root_cause_accuracy": rate(correct_roots, len(tp)),
        "root_cause_cases_correct": correct_roots,
        "financial_mae_usd_all_genuine": str(money(mean(errors))) if errors else None,
        "financial_mae_usd_detected_genuine": str(money(mean(matched_errors))) if matched_errors else None,
        "financial_exact_cases": sum(error == ZERO for error in errors),
        "evidence_complete_candidate_rate": rate(
            sum(all(item.evidence_completeness == "sufficient_for_candidate"
                    and item.supporting_evidence for item in supported[key]) for key in tp),
            len(tp),
        ),
        "duplicate_candidate_rate": rate(duplicate_count, result.candidate_count + duplicate_count),
        "multi_finding_genuine_cases": sum(len(supported[key]) > 1 for key in tp),
        "baseline_duration_ms": result.duration_ms,
    }


def main():
    started = perf_counter()
    content = sys.stdin.buffer.read(20_000_001)
    if len(content) > 20_000_000:
        raise ValueError("Analysis artifact exceeds evaluation size limit")
    result = Result.model_validate_json(content)
    if not re.fullmatch(r"[0-9a-f]{64}", result.dataset_fingerprint):
        raise ValueError("Invalid business fingerprint")
    path = Path("/evaluation") / f"{result.dataset_fingerprint}.manifest.json"
    manifest = json.loads(path.read_bytes())
    report = score(result, manifest)
    report["evaluation_duration_ms"] = round((perf_counter() - started) * 1000, 3)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
