"""Run against a credential-free challenge service. Stream as source, without a manifest mount."""

import concurrent.futures
import json
from copy import deepcopy
from decimal import Decimal
from importlib.util import find_spec
from pathlib import Path
from statistics import median
from time import perf_counter
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from app.analytics.baseline import configure_read_only, dataset_metadata
from app.config import Settings
from app.database import create_database_engine
from app.portfolio.verify import evidence_ids, valid_references
from app.analytics.contracts import Finding

BASE = "http://127.0.0.1:8080/api/v1"
OBJECTIVES = {
    "expense": "Investigate recurring service invoices, duplicate payments and legitimate installments.",
    "procurement": "Investigate supplier contractual rates, volume tiers and authorized pricing exceptions.",
    "margin": "Investigate why contribution profitability declined disproportionately to revenue in 2024. Identify the underlying financial drivers, distinguish legitimate business changes from avoidable inefficiencies, and prioritize management actions supported by financial evidence.",
}


def request(path, payload=None, expect=200):
    req = Request(BASE + path, data=json.dumps(payload).encode() if payload is not None else None,
                  headers={"Content-Type": "application/json"} if payload is not None else {})
    try:
        with urlopen(req, timeout=135) as reply:
            code = reply.status
            raw = reply.read()
    except HTTPError as exc:
        code = exc.code
        raw = exc.read()
    if expect is None:
        return code
    if code != expect:
        raise RuntimeError(f"{path} returned {code}, expected {expect}")
    return raw.decode() if path.partition("?")[0].endswith("/events") else json.loads(raw)


def measured(samples, category, operation):
    start = perf_counter()
    value = operation()
    samples.setdefault(category, []).append(round((perf_counter() - start) * 1000, 2))
    return value


def normalize_baseline(value):
    result = deepcopy(value)
    del result["execution_id"], result["duration_ms"]
    for domain in result["domains"].values():
        del domain["duration_ms"]
    return result


def run_investigation(category, window, samples):
    def execute():
        run = request("/investigations", {
            "objective": OBJECTIVES[category], "mode": "deterministic_demo",
            "scope": {"period": window},
        }, 202)
        prefix = f"/investigations/{run['id']}"
        stream = request(prefix + "/events")
        return request(prefix), stream

    def events(stream):
        return [json.loads(line[6:]) for line in stream.splitlines() if line.startswith("data: {")
                and line != "data: {}"]

    run, stream = measured(samples, f"investigation_{category}", execute)
    prefix = f"/investigations/{run['id']}"
    persisted = events(stream)
    cursor = persisted[len(persisted)//2]["sequence"]
    replay = events(request(prefix + f"/events?after={cursor}"))
    assert replay == [event for event in persisted if event["sequence"] > cursor]
    operations = {item["data"]["id"]: request(prefix + "/tools/" + item["data"]["id"])["result"]
                  for item in persisted if item["kind"] == "tool_completed"}
    report = run["report"]
    unmatched_calculations = sum(values != operations.get(key, {}).get("calculations")
                                 for key, values in report["calculations"].items())
    unmatched_findings = sum(not any(finding in operations.get(key, {}).get("findings", [])
                                     for key in report["finding_sources"].get(finding["finding_id"], []))
                            for finding in report["findings"])
    return {**run, "audit_checks": {
        "unsupported_structured_claims": unmatched_calculations + unmatched_findings,
        "replayed_events": len(replay),
        "real_mcp_tools": [op["tool"] for op in operations.values()],
        "tool_errors": sum(op["status"] != "ok" for op in operations.values()),
    }}


def change(path, action, version=1, expect=200):
    return request(path + "/transition", {"version": version, "action": action,
                    "reason": "Phase 7 local assessment decision.", "confirm": action == "approve"}, expect)


def benchmark_remediation(portfolio, samples):
    eligible = [item for item in portfolio["items"] if item["state"] == "eligible"
                and any(entry["classification"] == "observed_historical_loss" and
                        Decimal(entry["amount"]) > 0 for entry in item["exposures"])]
    assumptions = {"name": "base", "recovery_rate": "0.20", "future_realization_rate": "0",
                   "implementation_cost": "10.00", "annual_operating_cost": "0",
                   "delay_months": 0, "recovery_month": 3}
    for oid in [item["id"] for item in eligible[:5]]:
        endpoint = f"/opportunities/{oid}/scenario"
        measured(samples, "scenario", lambda: request(endpoint, assumptions))
        draft = measured(samples, "proposal_creation", lambda: request(
            "/remediations", {"opportunity_id": oid, "scenario": assumptions}, 201))
        path = "/remediations/" + draft["id"]
        request(path + "/simulate", {"version": 1, "confirm": True}, 409)
        change(path, "submit")
        measured(samples, "approval", lambda: change(path, "approve"))
        change(path, "approve", expect=409)
        simulated = measured(samples, "simulation", lambda: request(path + "/simulate", {"version": 1, "confirm": True}))
        assert simulated["realized_financial_benefit"] is None
    # On a separate opportunity, two concurrent confirmed calls must return the same record.
    if len(eligible) < 6:
        return {"benchmarked_workflows": min(len(eligible), 5), "concurrent_simulation": None}
    draft = request("/remediations", {"opportunity_id": eligible[5]["id"], "scenario": assumptions}, 201)
    path = "/remediations/" + draft["id"]
    change(path, "submit")
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(change, path, "approve", 1, None) for _ in range(2)]
        assert sorted(future.result() for future in futures) == [200, 409]
        calls = [pool.submit(request, path + "/simulate", {"version": 1, "confirm": True}) for _ in range(2)]
        completed = [call.result() for call in calls]
    detail = request(path)
    assert completed[0] == completed[1] and completed[0]["realized_financial_benefit"] is None
    assert len(detail["simulations"]) == 1 and sum(e["new_state"] == "approved" for e in detail["history"]) == 1
    return {"benchmarked_workflows": 5, "concurrent_approvals": 1, "concurrent_simulations": len(detail["simulations"])}


def summary(samples):
    return {name: {"n": len(values), "min_ms": min(values), "median_ms": median(values),
                   "max_ms": max(values)} for name, values in samples.items()}


def main():
    settings = Settings()
    assert settings.postgres_db in {"profit_intelligence_phase7_challenge", "profit_intelligence_phase7_postfix", "profit_intelligence_phase7_final",
                                    "profit_intelligence_phase7b_confirmation"}
    assert not settings.openai_api_key or not settings.openai_api_key.get_secret_value()
    assert not Path("/evaluation").exists() and find_spec("evaluation") is None
    assert not request("/investigations/capabilities")["live_available"]
    samples = {}
    overview = request("/enterprise/overview")
    request("/opportunities?limit=50")
    request("/analytics/baseline/run", {})
    for _ in range(10):
        measured(samples, "overview", lambda: request("/enterprise/overview"))
    baselines = [measured(samples, "baseline", lambda: request("/analytics/baseline/run", {})) for _ in range(3)]
    baseline = baselines[0]
    assert all(normalize_baseline(item) == normalize_baseline(baseline) for item in baselines)
    window = baseline["reporting_period"]
    fingerprint = baseline["dataset_fingerprint"]
    runs = {category: run_investigation(category, window, samples) for category in OBJECTIVES}
    for _ in range(2):
        run_investigation("margin", window, samples)

    candidates = []
    attempted = set()
    for finding in baseline["findings"]:
        if finding["status"] not in {"supported_candidate", "legitimate_activity", "insufficient_evidence"}:
            continue
        replay = deepcopy(finding)
        if replay["status"] != "supported_candidate":
            replay["status"] = "supported_candidate"
            replay["supporting_evidence"] = replay["supporting_evidence"] or replay["contradictory_evidence"][:1]
        candidates.append({"baseline": replay, "fingerprint": fingerprint})
        attempted.add(finding["finding_id"])

    verifications = [measured(samples, "individual_verification", lambda: request("/verifications", case))
                     for case in candidates[:8]]
    for index in range(8, len(candidates), 20):
        group = candidates[index:index + 20]
        verifications.extend(measured(samples, "batch_verification_max_20",
                                      lambda: request("/verifications/batch", {"candidates": group})))
    for record in verifications:
        if record["reconciliation_ms"] is not None:
            samples.setdefault("reconciliation", []).append(record["reconciliation_ms"])
    portfolio = request("/opportunities?limit=50")
    repeat = request("/verifications/batch", {"candidates": candidates[:8]})
    assert repeat == verifications[:8]
    assert request("/opportunities?limit=50")["totals"] == portfolio["totals"]
    for _ in range(10):
        measured(samples, "portfolio", lambda: request("/opportunities?limit=50"))
    engine = create_database_engine(settings)
    traced = []
    accepted = [row for row in verifications if row["outcome"] in {"verified", "verified_with_limitations"}]
    with engine.connect() as connection:
        db = configure_read_only(connection)
        assert db.exec_driver_sql("SHOW transaction_read_only").scalar_one() == "on"
        assert dataset_metadata(db)["fingerprint"] == fingerprint
        for row in accepted:
            finding = Finding.model_validate(row["recalculated"])
            identifiers = evidence_ids(finding)
            if identifiers and valid_references(db, identifiers):
                traced.append(row["id"])
    safeguards = benchmark_remediation(portfolio, samples)
    repeat_run = run_investigation("margin", window, {})
    scope_replay = next((finding for finding in repeat_run["report"]["findings"] if
                         finding["status"] == "supported_candidate" and finding["finding_id"] in attempted), None)
    if scope_replay:
        original_totals = request("/opportunities?limit=50")["totals"]
        ids = []
        for run in (runs["margin"], repeat_run):
            if not any(f["finding_id"] == scope_replay["finding_id"] for f in run["report"]["findings"]):
                continue
            record = request("/verifications", {"investigation_id": run["id"], "candidate_id": scope_replay["finding_id"]})
            ids.append(record["opportunity_id"])
        safeguards["cross_run_same_opportunity"] = bool(ids and ids[0] and len(set(ids)) == 1)
        safeguards["cross_run_portfolio_unchanged"] = request("/opportunities?limit=50")["totals"] == original_totals
    print(json.dumps({
        "baseline": baseline, "verifications": verifications, "portfolio": portfolio, "runs": runs,
        "evidence_traceable": traced, "attempted_candidate_count": len(attempted),
        "reproducibility": {"baseline_runs_equal": len(baselines), "exact_verification_replays": len(repeat)},
        "benchmarks": summary(samples), "safeguards": safeguards,
        "dimensions": {key: overview[key] for key in ("fact_count", "store_count", "vendor_count", "product_count")},
    }))


if __name__ == "__main__":
    main()
