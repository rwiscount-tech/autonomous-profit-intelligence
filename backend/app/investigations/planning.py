"""Compact live decision protocol and evidence-based completion rules."""

import re
from typing import Annotated, Literal

from pydantic import Field

from app.analytics.contracts import Model
from app.analytics.finance import Recurrence, Scenario

from .contracts import Query


class DecisionQuery(Query):
    scenario: Scenario | None = None
    recurrence: Recurrence | None = None


class Action(Model):
    tool: str
    query: DecisionQuery = Field(default_factory=DecisionQuery)


class Decision(Model):
    calls: Annotated[list[Action], Field(max_length=3)] = Field(default_factory=list)
    finish: bool = False
    outside_scope: bool = False


def objective_domains(objective):
    words = objective.lower()
    if ("cross-domain" in words or ("procurement" in words and "expenses" in words and "promotion" in words)):
        return "cross_domain", ("expense", "procurement", "margin")
    if re.search(r"contribution.*(declin|deterior)|disproportionately", words):
        return "margin_variance", ("margin",)
    if re.search(r"supplier pricing|contractual pricing|supplier compliance", words):
        return "supplier", ("procurement",)
    return "general", ()


def outstanding(objective, outputs):
    focus, domains = objective_domains(objective)
    successful = [result for _, result in outputs if result.status == "ok"]
    findings = [finding for result in successful for finding in result.findings]
    gaps = []
    if focus == "margin_variance":
        if not any("margin_gross_cogs" in result.calculations for result in successful):
            gaps.append("Reconcile net sales and contribution and identify material variance drivers.")
        if not any("procurement_authorized_rate_change" in result.calculations for result in successful):
            gaps.append("Examine pricing as a competing explanation for the recorded cost movement.")
    if focus == "supplier" and not any(result.tool in {"detect_procurement_anomalies", "compare_invoice_to_contract"}
                                        for result in successful):
        gaps.append("Screen applicable supplier contracts for anomalies.")
    for domain in domains:
        candidates = [f for f in findings if f.category == domain and f.status == "supported_candidate"
                      and f.supporting_evidence and f.exposure]
        if not candidates:
            gaps.append(f"Collect material {domain} candidates with supporting evidence.")
        if not any(f.category == domain and f.status == "legitimate_activity" and f.contradictory_evidence
                   for f in findings):
            gaps.append(f"Evaluate legitimate {domain} explanations with contradictory evidence.")
        if domain == "procurement" and candidates and not any(
            e.entity == "term" for f in candidates for e in f.supporting_evidence
        ):
            gaps.append("Link procurement candidates to applicable contractual terms.")
    return gaps


def catalog_prompt(tools):
    entries = {name: (tool.description or "") for name, tool in tools.items()}
    return (
        "Choose up to three independent MCP operations per decision. Every call carries a query object. "
        "For comparison calls, use an empty query for default adjacent windows or supply BOTH previous and period "
        "as {start,end}, with exclusive ends; never send just one. For domain probes query supports limit (1–8), "
        "offset, period and status (supported_candidate, legitimate_activity, insufficient_evidence). "
        "Omit status on initial domain pages to retrieve candidates and legitimate comparisons together. "
        "Use status=legitimate_activity when you need more evidence about an alternative explanation. "
        "Prioritize the listed evidence gaps. A variance bridge alone cannot establish a policy violation. "
        "For year-specific objectives, use the requested calendar year as the current window and for related candidates. "
        "Evidence retrieval takes finding_id from a prior result, never a source record UUID. "
        "Scenario requires a prior finding_id and scenario fields name, recovery_rate, future_realization_rate, "
        "implementation_cost, annual_operating_cost, delay_months, recovery_month. "
        "The server validates every call. When evidence covers the objective, finish, or finish with "
        "limitations when no useful work remains. Do not repeat equivalent operations. Catalog: " + str(entries)
    )


DECISION_TOOL = {
    "type": "function", "name": "investigation_decision", "strict": False,
    "description": "Select a batch of independent tools or conclude the investigation.",
    "parameters": Decision.model_json_schema(),
}


def relevant_tools(gaps, catalog):
    """Narrow recognized objectives to tools that can address current evidence gaps."""
    probes = {
        "expense": {"detect_expense_anomalies", "compare_invoice_records",
                    "analyze_payment_allocations", "analyze_recurring_expenses"},
        "procurement": {"detect_procurement_anomalies", "compare_invoice_to_contract",
                        "analyze_volume_discount_compliance"},
        "margin": {"analyze_promotion_performance", "analyze_fulfillment_cost_variance"},
    }
    selected = set()
    for gap in gaps:
        if gap.startswith("Reconcile net sales"):
            selected |= {"analyze_enterprise_financial_variance", "analyze_margin_variance"}
        elif gap.startswith("Examine pricing"):
            selected |= {"analyze_enterprise_financial_variance", "analyze_purchase_price_variance"}
        elif gap.startswith(("Screen applicable supplier", "Link procurement")):
            selected |= probes["procurement"]
        else:
            selected |= next((names for domain, names in probes.items() if f" {domain} " in gap), set())
    return {name: tool for name, tool in catalog.items() if name in selected} or catalog
