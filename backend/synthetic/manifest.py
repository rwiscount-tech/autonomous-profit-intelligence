from collections import defaultdict
from hashlib import sha256

from .records import canonical


def case(category, subtype, genuine, affected, start, end, reason, evidence, impacts, assumptions):
    ids = {name: [str(row["id"]) for row in rows] for name, rows in affected.items()}
    exposed = [f"{name}:{identifier}" for name, values in ids.items()
               if name in {"invoice", "sale", "fulfillment"} for identifier in values]
    case_key = sha256(canonical(ids)).hexdigest()[:24]
    return {
        "case_id": case_key,
        "category": category,
        "subtype": subtype,
        "genuine": genuine,
        "affected_records": ids,
        "start_date": start.isoformat(),
        "end_date_exclusive": end.isoformat(),
        "expected_root_cause": reason,
        "expected_evidence": evidence,
        "impact": [{"classification": key, "amount": f"{value:.2f}", "currency": "USD",
                    "measurement": "exact_under_documented_accounting_rule"}
                   for key, value in impacts.items()],
        "assumptions": assumptions,
        "exposure_ids": sorted(exposed),
    }


def document(config, fingerprint, cases):
    return {
        "schema_version": 1,
        "config": config.model_dump(mode="json"),
        "seed": config.seed,
        "fingerprint": fingerprint,
        "cases": sorted(cases, key=lambda item: item["case_id"]),
    }


def distribution(cases):
    counts = defaultdict(int)
    for item in cases:
        counts[f"{item['category']}_{'genuine' if item['genuine'] else 'benign'}"] += 1
    return dict(sorted(counts.items()))
