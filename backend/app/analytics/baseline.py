from collections import defaultdict
from time import perf_counter
from uuid import uuid4

from sqlalchemy import Connection, text

from .contracts import Category, DomainStats, Finding, Limitation, Period, Result, Status
from .data import PROBE_LIMIT
from .expense import detect_expense
from .finance import ZERO
from .margin import detect_margin
from .procurement import detect_procurement

DETECTORS = {
    Category.EXPENSE: detect_expense,
    Category.PROCUREMENT: detect_procurement,
    Category.MARGIN: detect_margin,
}


class DatasetUnavailable(ValueError):
    pass


class ScopeOutsideDataset(ValueError):
    pass


def dataset_metadata(connection):
    if connection.scalar(text("SELECT to_regclass('enterprise.analytics_dataset')")) is None:
        raise DatasetUnavailable("Apply analytical metadata migration before running the baseline")
    row = connection.execute(text("""
        SELECT d.start_date,d.end_date,d.fingerprint,e.name,e.currency FROM enterprise.analytics_dataset d
        JOIN enterprise.enterprise e ON e.id=d.enterprise_id
    """)).mappings().one_or_none()
    if row is None:
        raise DatasetUnavailable("Generate a dataset before running the baseline")
    return row


def validate_period(period, row):
    if period.start < row["start_date"] or period.end > row["end_date"]:
        raise ScopeOutsideDataset("The reporting period falls outside the active dataset")


def value(item):
    return sum((entry.amount for entry in item.exposure), ZERO)


def deduplicate(items: list[Finding]):
    counts = defaultdict(int)
    retained = []
    seen = set()
    for item in sorted(items, key=lambda finding: (
        finding.status != Status.SUPPORTED, -value(finding), finding.finding_id
    )):
        signature = (item.category, item.status, tuple(sorted(item.exposure_ids)),
                     tuple(sorted(part.classification for part in item.exposure)))
        if signature in seen:
            counts[item.category] += 1
            continue
        retained.append(item)
        seen.add(signature)
    return retained, counts


def financial_totals(items):
    totals = defaultdict(lambda: ZERO)
    used = set()
    omitted = 0
    for item in sorted(items, key=lambda finding: (finding.category != Category.EXPENSE, -value(finding), finding.finding_id)):
        if item.status != Status.SUPPORTED:
            continue
        keys = set(item.exposure_ids)
        if keys & used:
            omitted += 1
            continue
        used |= keys
        for entry in item.exposure:
            totals[entry.classification] += entry.amount
    return dict(totals), omitted


def run_baseline(connection: Connection, request) -> Result:
    started = perf_counter()
    row = dataset_metadata(connection)
    scope = request.scope
    period = scope.period or Period(start=row["start_date"], end=row["end_date"])
    validate_period(period, row)
    items = []
    limitations = [
        Limitation(code="coverage", detail="Evidence covers recorded obligations, pricing terms, promotions, and fulfillment. Independent verification is pending."),
        Limitation(code="period_cutoff", detail="Allocations and credits use records dated before the reporting cutoff."),
        Limitation(code="financial_totals", detail="Exposure totals cover returned, non-overlapping candidates only and are reported by classification."),
    ]
    durations = {}
    raw_counts = {}
    for category in scope.categories:
        timer = perf_counter()
        if (category == Category.PROCUREMENT and scope.entities.stores
                or category == Category.EXPENSE and scope.entities.products):
            result, capped = [], False
            limitations.append(Limitation(
                code="unsupported_filter", detail=f"{category.value.capitalize()} analysis was skipped because the requested entity scope lacks attribution."
            ))
        else:
            result, capped = DETECTORS[category](connection, period, scope)
        if capped:
            limitations.append(Limitation(code="probe_limit", detail=f"{category.value.capitalize()} analysis reached the {PROBE_LIMIT}-record probe limit. Narrow the scope for additional coverage."))
        durations[category] = round((perf_counter() - timer) * 1000, 3)
        raw_counts[category] = len(result)
        items.extend(result)
    deduped, duplicates = deduplicate(items)
    retained = []
    stats = {}
    for category in scope.categories:
        counts = defaultdict(int)
        category_items = [item for item in deduped if item.category == category]
        evidence = 0
        omitted = 0
        for item in category_items:
            if counts[item.status] >= scope.limit_per_status:
                omitted += 1
                continue
            retained.append(item)
            counts[item.status] += 1
            evidence += len(item.supporting_evidence) + len(item.contradictory_evidence)
        if omitted:
            limitations.append(Limitation(code="result_limit", detail=f"{category.value.capitalize()} findings omitted by per-status limit: {omitted}."))
        stats[category] = DomainStats(
            duration_ms=durations[category], anomalies=raw_counts[category],
            candidates=counts[Status.SUPPORTED], legitimate=counts[Status.LEGITIMATE],
            insufficient=counts[Status.INSUFFICIENT] + counts[Status.SIGNAL], omitted=omitted,
            duplicate_candidates=duplicates[category], evidence_references=evidence,
        )
    totals, overlap = financial_totals(retained)
    if overlap:
        limitations.append(Limitation(code="overlapping_exposure", detail=f"{overlap} supported findings share economic events with another finding. Their amounts were excluded from aggregate totals."))
    return Result(
        execution_id=uuid4(), dataset_fingerprint=row["fingerprint"], enterprise_name=row["name"],
        reporting_period=period, duration_ms=round((perf_counter() - started) * 1000, 3),
        anomaly_count=sum(item.anomalies for item in stats.values()),
        candidate_count=sum(item.candidates for item in stats.values()),
        legitimate_count=sum(item.legitimate for item in stats.values()),
        insufficient_count=sum(item.insufficient for item in stats.values()), domains=stats,
        findings=retained, exposure_totals=totals, limitations=limitations,
    )


def configure_read_only(connection: Connection):
    connection = connection.execution_options(isolation_level="REPEATABLE READ")
    connection.execute(text("SET TRANSACTION READ ONLY"))
    connection.execute(text("SET LOCAL statement_timeout = '15s'"))
    return connection
