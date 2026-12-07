from hashlib import sha256

from .contracts import Assumption, Category, Evidence, Finding, Period, Signal, Status
from .finance import money, relative_pct

EVIDENCE_LIMIT = 16


def reference(entity, identifier, period, purpose, operation, fields, *, contradicts=False):
    return Evidence(
        entity=entity, record_id=identifier, period=period, purpose=purpose,
        operation=operation, fields={key: str(value) for key, value in fields.items() if value is not None},
        classification="contradictory" if contradicts else "supporting",
    )


def finding(category: Category, subtype, status, period, entity_ids, observed, expected, threshold,
            code, reason, methodology, evidence, exposure_ids, exposures=(), assumptions=(),
            questions=(), next_steps=()):
    identifiers = tuple(sorted(set(exposure_ids)))
    identifier = sha256(("|".join((category.value, subtype, *identifiers))).encode()).hexdigest()[:32]
    supporting = tuple(item for item in evidence if item.classification == "supporting")[:EVIDENCE_LIMIT]
    contradictory = tuple(item for item in evidence if item.classification == "contradictory")[:EVIDENCE_LIMIT]
    return Finding(
        finding_id=identifier, category=category, subtype=subtype, status=status, period=period,
        entity_ids=tuple(sorted(set(entity_ids))),
        anomaly=Signal(category=category, detector=subtype, metric=subtype.replace("_", " "),
                       observed=money(observed), expected=money(expected),
                       absolute_variance=money(abs(observed - expected)),
                       relative_variance_pct=relative_pct(observed, expected), period=period,
                       materiality_threshold=threshold, entity_ids=tuple(sorted(set(entity_ids)))),
        root_cause_code=code, root_cause=reason, methodology=methodology,
        supporting_evidence=supporting, contradictory_evidence=contradictory,
        exposure=tuple(exposures), exposure_ids=identifiers,
        assumptions=tuple(Assumption(description=description) for description in assumptions),
        evidence_completeness="partial" if status in {Status.INSUFFICIENT, Status.SIGNAL} else "sufficient_for_candidate",
        unresolved_questions=tuple(questions), next_steps=tuple(next_steps),
    )
