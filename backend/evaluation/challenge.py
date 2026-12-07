"""Score Phase 7 results offline. Case expectations are never provided to the capture runtime."""

import json
import re
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

from app.analytics.contracts import Finding, Result, Status

from .score import CLASSIFICATIONS, accepted_roots, classify, match, rate

ACCEPTED = {"verified", "verified_with_limitations"}


def case_amounts(case, findings):
    expected = defaultdict(Decimal)
    actual = defaultdict(Decimal)
    used = set()
    for item in case["impact"]:
        expected[CLASSIFICATIONS[item["classification"]]] += Decimal(item["amount"])
    for finding in sorted(findings, key=lambda row: (-sum(x.amount for x in row.exposure), row.finding_id)):
        keys = set(finding.exposure_ids)
        if keys & used:
            continue
        used.update(keys)
        for exposure in finding.exposure:
            actual[exposure.classification] += exposure.amount
    return ({str(k): str(v) for k, v in expected.items() if v},
            {str(k): str(v) for k, v in actual.items() if v})


def score_stage(baseline, findings, cases, positive_status=None):
    matched, unmatched, tied = match(baseline.model_copy(update={"findings": findings}), cases)
    selected = {key: [item for item in items if positive_status is None or item.status == positive_status]
                for key, items in matched.items()}
    positive = {key for key, items in selected.items() if items}
    relevant = {key: case for key, case in cases.items() if case["disposition"] != "ambiguous"}
    stage = classify(relevant, positive)
    stage["f1"] = rate(2*stage["tp"], 2*stage["tp"] + stage["fp"] + stage["fn"])
    details = []
    genuine_errors = []
    basis = Decimal(0)
    root_hits = classification_hits = 0
    for key, case in cases.items():
        items = selected.get(key, [])
        expected, actual = case_amounts(case, items)
        error = sum((abs(Decimal(expected.get(label, "0")) - Decimal(actual.get(label, "0")))
                     for label in expected.keys() | actual.keys()), Decimal(0))
        root_ok = bool(items and all(item.root_cause_code in accepted_roots(case) for item in items))
        class_ok = expected.keys() == actual.keys()
        if case["disposition"] == "genuine":
            genuine_errors.append(error)
            basis += sum(map(Decimal, expected.values()), Decimal(0))
            if items:
                root_hits += root_ok
                classification_hits += class_ok
        details.append({"case": key, "domain": case["category"], "pattern": case["subtype"],
                        "label": case["disposition"], "selected": len(items),
                        "observed_dispositions": sorted({str(row.status) for row in matched.get(key, [])}),
                        "expected_exposure_usd": expected, "actual_exposure_usd": actual,
                        "absolute_classified_error_usd": str(error),
                        "root_matches": root_ok if items and case["genuine"] else None})
    total_error = sum(genuine_errors, Decimal(0))
    stage.update({
        "root_accuracy_detected_genuine": rate(root_hits, stage["tp"]),
        "classification_accuracy_detected_genuine": rate(classification_hits, stage["tp"]),
        "financial_mae_usd_all_genuine": str(round(total_error / len(genuine_errors), 2)) if genuine_errors else None,
        "financial_max_error_usd_all_genuine": str(max(genuine_errors)) if genuine_errors else None,
        "financial_absolute_error_usd_all_genuine": str(total_error),
        "financial_expected_basis_usd_all_genuine": str(basis),
        "relative_absolute_error_all_genuine": rate(float(total_error), float(basis)),
        "exact_genuine_cases": sum(value == 0 for value in genuine_errors),
        "legitimate_benign_dispositions": sum(
            any(item.status == Status.LEGITIMATE for item in matched.get(key, []))
            for key, case in relevant.items() if not case["genuine"]
        ),
        "ambiguous_insufficient": sum(
            any(item.status == Status.INSUFFICIENT for item in matched.get(key, []))
            for key, case in cases.items() if case["disposition"] == "ambiguous"
        ),
        "ambiguous_positive": sum(cases[key]["disposition"] == "ambiguous" for key in positive),
        "ambiguous_positive_findings": sum(len(items) for key, items in selected.items()
                                          if cases[key]["disposition"] == "ambiguous"),
        "unmatched_positive_findings": sum(positive_status is None or item.status == positive_status for item in unmatched),
        "tied_positive_findings": sum(positive_status is None or item.status == positive_status for item in tied),
        "benign_positive_findings": sum(len(items) for key, items in selected.items()
                                       if cases[key]["disposition"] == "benign"),
    })
    return stage, details


def as_findings(items):
    return [Finding.model_validate(item) for item in items]


def evaluate(capture, manifest):
    baseline = Result.model_validate(capture["baseline"])
    assert baseline.dataset_fingerprint == manifest["fingerprint"]
    cases = {item["case_id"]: item for item in manifest["cases"]}
    accepted = [row for row in capture["verifications"] if row["outcome"] in ACCEPTED]
    assert all(row["fingerprint"] == baseline.dataset_fingerprint for row in accepted)
    independent = as_findings([row["recalculated"] for row in accepted])
    screening, _ = score_stage(baseline, baseline.findings, cases)
    discovery, discovery_cases = score_stage(baseline, baseline.findings, cases, Status.SUPPORTED)
    verification, verification_cases = score_stage(baseline, independent, cases, Status.SUPPORTED)
    by_domain = {}
    for domain in baseline.domains:
        subpopulation = {key: item for key, item in cases.items() if item["category"] == domain}
        detected, _ = score_stage(baseline, [row for row in baseline.findings if row.category==domain],
                                  subpopulation, Status.SUPPORTED)
        verified, _ = score_stage(baseline, [row for row in independent if row.category==domain],
                                  subpopulation, Status.SUPPORTED)
        by_domain[domain] = {"supported": detected, "verified": verified}
    modes = {}
    for domain, run in capture["runs"].items():
        report = run["report"]
        findings = as_findings(report["findings"])
        relevant = [row for row in findings if row.category == domain]
        scoped = {key: case for key, case in cases.items() if case["category"] == domain}
        metrics, _ = score_stage(baseline, relevant, scoped, Status.SUPPORTED)
        modes[domain] = {
            "status": run["state"], "termination": report["termination"],
            "duration_ms": report["duration_ms"], "tool_invocations": report["usage"]["tool_invocations"],
            "model_requests": report["usage"]["model_requests"], "estimated_cost": report["usage"]["estimated_cost"],
            "findings": len(findings), "findings_in_objective_domain": len(relevant),
            "objective_domain_supported_case_matches": metrics["tp"],
            "findings_with_supporting_evidence": sum(bool(row.supporting_evidence) for row in findings),
            "findings_with_contradictory_evidence": sum(bool(row.contradictory_evidence) for row in findings),
            "limitations": len(report["limitations"]),
            **run.get("audit_checks", {}),
        }
    inventory = capture["portfolio"]
    aggregates = defaultdict(Decimal)
    keys = Counter()
    for opportunity in inventory["items"]:
        if opportunity["state"] != "eligible":
            continue
        keys.update(set(opportunity["exposure_ids"]))
        for exposure in opportunity["exposures"]:
            aggregates[exposure["classification"]] += Decimal(exposure["amount"])
    reported = {key: Decimal(value) for key,value in inventory["totals"].items()}
    expected_persisted_ids = {row["opportunity_id"] for row in accepted}
    assert len(inventory["items"]) == inventory["unique_exposures"] + inventory["excluded_overlap"]
    assert expected_persisted_ids == {item["id"] for item in inventory["items"]}
    original_matches, _, _ = match(baseline.model_copy(update={
        "findings": as_findings([row["original"] for row in capture["verifications"]]),
    }), cases)
    outcome_by_candidate = {row["candidate_id"]: row["outcome"] for row in capture["verifications"]}
    for detail in verification_cases:
        items = original_matches.get(detail["case"], [])
        detail["submitted_verification_outcomes"] = sorted({outcome_by_candidate[item.finding_id] for item in items})

    unresolved_positive = verification["unmatched_positive_findings"] + verification["tied_positive_findings"]
    report = {
        "fingerprint": manifest["fingerprint"], "seed": manifest["seed"],
        "population": dict(Counter(case["disposition"] for case in cases.values())),
        "dimensions": capture["dimensions"],
        "screening": screening, "supported": discovery, "verified": verification,
        "domains": by_domain, "deterministic_objective_runs": modes,
        "accepted_findings": len(accepted),
        "unsupported_verified_findings": verification["benign_positive_findings"] + verification["ambiguous_positive_findings"],
        "unadjudicated_verified_findings": unresolved_positive,
        "traceable_verified_findings": len(capture["evidence_traceable"]),
        "verification_outcomes": dict(Counter(v["outcome"] for v in capture["verifications"])),
        "unique_exposures": inventory["unique_exposures"], "overlap_excluded": inventory["excluded_overlap"],
        "duplicate_eligible_economic_keys": sum(count - 1 for count in keys.values()),
        "portfolio_aggregation_error_usd": str(sum((abs(aggregates.get(k, 0) - reported.get(k, 0))
                                                    for k in aggregates.keys() | reported.keys()), Decimal(0))),
        "portfolio_by_classification_usd": inventory["totals"],
        "reproducibility": capture["reproducibility"],
        "performance": capture["benchmarks"], "approval_safeguards": capture["safeguards"],
    }
    return {**report, "cases": {"discovery": discovery_cases, "verification": verification_cases}}


def main():
    data = sys.stdin.buffer.read(25_000_001)
    if len(data) > 25_000_000:
        raise ValueError("Evaluation capture exceeds size limit")
    capture = json.loads(data)
    fingerprint = capture["baseline"]["dataset_fingerprint"]
    if not re.fullmatch(r"[0-9a-f]{64}", fingerprint):
        raise ValueError("Invalid dataset fingerprint")
    frozen = (Path("/evaluation") / f"{fingerprint}.manifest.json").read_bytes()
    output = evaluate(capture, json.loads(frozen))
    print(json.dumps({**output, "manifest_sha256": sha256(frozen).hexdigest()}, indent=2))


if __name__ == "__main__":
    main()
