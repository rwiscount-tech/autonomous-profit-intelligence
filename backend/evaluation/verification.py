"""Offline verification scoring. The runtime sends completed results only."""

import json
import re
import sys
from collections import Counter
from pathlib import Path

from app.analytics.contracts import Result
from app.portfolio.contracts import Verification

from .score import score


def evaluate(payload, manifest):
    baseline = Result.model_validate(payload["baseline"])
    rows = [Verification.model_validate(row) for row in payload["verifications"]]
    if any(row.fingerprint != baseline.dataset_fingerprint for row in rows):
        raise ValueError("Verification fingerprint mismatch")
    accepted = [row for row in rows if row.outcome in {"verified","verified_with_limitations"}]
    if any(not row.recalculated or not row.recalculated.supporting_evidence for row in accepted):
        raise ValueError("Verified rows require independently reconstructed source evidence")
    report = score(baseline.model_copy(update={"findings":[row.recalculated for row in accepted]}),manifest)
    report["verification_outcomes"] = dict(Counter(row.outcome for row in rows))
    report["accepted_source_citations"] = sum(len(row.recalculated.supporting_evidence) +
                                               len(row.recalculated.contradictory_evidence) for row in accepted)
    report["unique_persisted_exposures"] = len({row.opportunity_id for row in accepted})
    report["exact_amount_reconstructions"] = sum(not any(row.discrepancies.values()) for row in accepted)
    return report


def main():
    content = sys.stdin.buffer.read(25_000_001)
    if len(content)>25_000_000:
        raise ValueError("Evaluation artifact is too large")
    payload = json.loads(content)
    fingerprint = payload["baseline"]["dataset_fingerprint"]
    if not re.fullmatch(r"[a-f0-9]{64}",fingerprint):
        raise ValueError("Invalid fingerprint")
    manifest = json.loads((Path("/evaluation") / f"{fingerprint}.manifest.json").read_text())
    print(json.dumps(evaluate(payload,manifest),indent=2))


if __name__ == "__main__":
    main()
