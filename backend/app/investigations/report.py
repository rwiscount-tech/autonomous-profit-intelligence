from decimal import Decimal

from app.analytics.baseline import deduplicate, financial_totals
from app.analytics.contracts import Status

from .contracts import Hypothesis, Report

FOLLOW_UP = {
    "expense": "Reconcile disputed balances against source invoices, payment records and supplier statements.",
    "procurement": "Validate applicable rates and any later credits with procurement before pursuing recovery.",
    "margin": "Reconcile authorized costs and offers. Assess demand response before changing promotion policy.",
}


def build_report(run, state, termination, outputs, priority, usage, duration, proposed):
    output_map = {str(identifier): result for identifier, result in outputs if result.status == "ok"}
    ordered = [output_map[key] for key in dict.fromkeys([*priority, *output_map]) if key in output_map]
    findings, _ = deduplicate([item for result in ordered for item in result.findings])
    order = {id(result): index for index, result in enumerate(ordered)}
    sources = {
        item.finding_id: [key for key, result in output_map.items()
                          if any(candidate.finding_id == item.finding_id for candidate in result.findings)]
        for item in findings
    }
    findings.sort(key=lambda item: min(order[id(output_map[key])] for key in sources[item.finding_id]))
    calculations = {key: result.calculations for key, result in output_map.items() if result.calculations}
    totals, overlap = financial_totals(findings)
    candidates = [item for item in findings if item.status == Status.SUPPORTED]
    legitimate = [item for item in findings if item.status == Status.LEGITIMATE]
    summary = f"Reviewed available analytical evidence. Found {len(candidates)} supported candidates and {len(legitimate)} legitimate dispositions in returned results."
    observations = []
    for result in ordered:
        values = result.calculations
        if "prior_net_sales" in values:
            sales = Decimal(values["current_net_sales"]) - Decimal(values["prior_net_sales"])
            contribution = Decimal(values["current_contribution"]) - Decimal(values["prior_contribution"])
            summary = f"Comparable-period net sales changed by USD {sales:,.2f} and contribution profit changed by USD {contribution:,.2f}. " + summary
            drivers = {key.removeprefix("margin_"): Decimal(value) for key, value in values.items()
                       if key.startswith("margin_") and key != "margin_residual"}
            observations.extend(f"{key.replace('_', ' ')} contributed USD {amount:,.2f} to the recorded contribution bridge."
                                for key, amount in sorted(drivers.items(), key=lambda pair: abs(pair[1]), reverse=True)[:3])
            break
    for result in ordered:
        values = result.calculations
        if "procurement_authorized_rate_change" in values:
            approved = Decimal(values["procurement_authorized_rate_change"])
            unexplained = Decimal(values["procurement_unexplained_billed_rate_change"])
            observations.append(f"Recorded procurement rate change included USD {approved:,.2f} in authorized effects and USD {unexplained:,.2f} in unexplained billed-rate effects.")
            break
    hypotheses = list(proposed)
    for item in findings[:30]:
        hypotheses.append(Hypothesis(
            id=item.finding_id, question=item.root_cause, entity_ids=list(item.entity_ids),
            status={Status.SUPPORTED: "supported", Status.LEGITIMATE: "rejected"}.get(item.status, "insufficient_evidence"),
            supporting_refs=[f"{e.entity}:{e.record_id}" for e in item.supporting_evidence],
            contradictory_refs=[f"{e.entity}:{e.record_id}" for e in item.contradictory_evidence],
            missing=" ".join(item.unresolved_questions) or None, next_action=FOLLOW_UP[item.category],
        ))
    limitations = ["Candidate findings remain pending independent verification.",
                   "Findings and exposure totals cover the retrieved analytical pages."]
    limitations.extend(dict.fromkeys(item for result in ordered for item in result.limitations))
    if overlap:
        limitations.append("Overlapping economic events were excluded from exposure aggregation.")
    if state != "completed":
        limitations.append(f"Execution ended with {termination.replace('_', ' ')}.")
    return Report(
        investigation_id=run.id, objective=run.objective, mode=run.mode, fingerprint=run.context.fingerprint,
        scope=run.context.scope, period=run.context.period, status=state, summary=summary,
        observations=observations, hypotheses=hypotheses, findings=findings, finding_sources=sources, financial_exposure=totals,
        calculations=calculations, assumptions=list(dict.fromkeys(a.description for f in findings for a in f.assumptions)),
        limitations=limitations, unresolved=list(dict.fromkeys(q for f in findings for q in f.unresolved_questions))[:20],
        follow_up=list(dict.fromkeys(FOLLOW_UP[f.category] for f in candidates)), usage=usage,
        duration_ms=duration, termination=termination,
    )
