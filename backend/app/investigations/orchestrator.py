import asyncio
from copy import deepcopy
import json
import re
from time import perf_counter
from decimal import Decimal
from uuid import uuid4

from pydantic import ValidationError

from .client import mcp_session
from .contracts import Hypothesis, ToolResult, Usage
from .policy import demo_plan
from .planning import DECISION_TOOL, Decision, catalog_prompt, objective_domains, outstanding, relevant_tools
from .provider import OpenAIProvider, ProviderBudget, ProviderFailure
from .report import build_report

QUESTIONS = {
    "contribution": "Which recorded drivers account for the change in contribution?",
    "pricing": "Do billed rates agree with the recorded contract terms and exceptions?",
    "settlement": "Do payments exceed an authorized payable after posted credits?",
    "promotion": "Do booked discounts and fulfillment costs agree with approvals?",
}
MODEL_EVIDENCE_FIELDS = {"quantity", "allocated_cash", "net_payable", "unit_price", "billed_unit_price",
                         "applicable_unit_price", "volume_threshold", "authorized_unit_discount",
                         "actual_cost", "approved_cost", "stacking_allowed", "booked_amount"}



class StopRun(Exception):
    def __init__(self, state, reason):
        self.state, self.reason = state, reason


def evidence_for_model(finding):
    return [{
        "ref": f"{item.entity}:{item.record_id}", "polarity": item.classification,
        "fields": {name: value for name, value in item.fields.items()
                   if name in MODEL_EVIDENCE_FIELDS and re.fullmatch(r"-?\d+(?:\.\d+)?|True|False", value)},
    } for item in (*finding.supporting_evidence[:2], *finding.contradictory_evidence[:2])]


def adjudicate(hypothesis, findings):
    supported = [finding for finding in findings if finding.status == "supported_candidate"]
    legitimate = [finding for finding in findings if finding.status == "legitimate_activity"]
    hypothesis.entity_ids = sorted({identifier for finding in findings for identifier in finding.entity_ids})[:12]
    hypothesis.supporting_refs = sorted({f"{e.entity}:{e.record_id}" for f in supported
                                         for e in f.supporting_evidence})[:12]
    hypothesis.contradictory_refs = sorted({f"{e.entity}:{e.record_id}" for f in legitimate
                                            for e in f.contradictory_evidence})[:12]
    hypothesis.status = "supported" if supported else "rejected" if legitimate else "insufficient_evidence"
    if not supported and not legitimate:
        hypothesis.missing = ("See reconciled bridge calculation references for recorded drivers. Causal attribution requires more evidence."
                              if hypothesis.id == "contribution" else "Relevant source evidence is incomplete.")


def related(topic, item):
    return (topic == "settlement" and item.category == "expense"
            or topic == "pricing" and item.category == "procurement"
            or topic == "promotion" and item.subtype == "promotion_discount"
            or topic == "contribution" and item.category == "margin")


def controlled_failure(error):
    if isinstance(error, BaseExceptionGroup):
        for child in error.exceptions:
            result = controlled_failure(child)
            if result is not None:
                return result
    if isinstance(error, StopRun):
        return error.state, error.reason
    if isinstance(error, ProviderBudget):
        return "budget_exhausted", str(error)
    if isinstance(error, ProviderFailure):
        return "failed", str(error)
    if isinstance(error, asyncio.CancelledError):
        return "cancelled", "user_cancelled"
    if isinstance(error, TimeoutError):
        return "budget_exhausted", "wall_clock_limit"
    return None


class Manager:
    def __init__(self, settings, store):
        self.settings, self.store = settings, store
        self.tasks = {}
        self.started = set()
        self.cancelled = set()
        self.finalizing = set()
        self.closing = False
        self.pending = 0

    def launch(self, run):
        self.tasks[run.id] = asyncio.create_task(self.execute(run))
        self.tasks[run.id].add_done_callback(lambda task: self.release(run.id, task))

    def release(self, identifier, task):
        self.tasks.pop(identifier, None)
        self.started.discard(identifier)
        self.cancelled.discard(identifier)
        self.finalizing.discard(identifier)
        if not task.cancelled():
            task.exception()

    def cancel(self, identifier):
        if identifier in self.tasks and identifier not in self.cancelled and identifier not in self.finalizing:
            self.cancelled.add(identifier)
            if identifier in self.started:
                self.tasks[identifier].cancel()
            return True
        return False

    async def close(self):
        self.closing = True
        for identifier in list(self.tasks):
            self.cancel(identifier)
        if self.tasks:
            await asyncio.gather(*self.tasks.values(), return_exceptions=True)

    async def execute(self, run):
        self.started.add(run.id)
        start = perf_counter()
        outputs, priority, hypotheses, observations = [], [], [], []
        usage = Usage()
        signatures = set()
        live_gaps = []
        state, reason = "failed", "investigation_unavailable"

        async def event(kind, **data):
            await asyncio.to_thread(self.store.append, run.id, kind, **data)

        async def transition(stage):
            await asyncio.to_thread(self.store.transition, run.id, stage)

        async def invoke(session, tools, name, arguments):
            if name not in tools or not isinstance(arguments, dict) or set(arguments) != {"query"} or not isinstance(arguments["query"], dict):
                await event("tool_rejected", reason="unknown_tool_or_argument_shape")
                return None
            # Canonicalize omitted defaults for deduplication separately from validation at the MCP server.
            canonical = {**arguments["query"], "offset": arguments["query"].get("offset",0),
                         "limit": arguments["query"].get("limit",5)}
            signature = (name, json.dumps(canonical, sort_keys=True, separators=(",", ":")))
            if signature in signatures:
                await event("tool_rejected", tool=name, reason="repeated_equivalent_call")
                return None
            signatures.add(signature)
            if usage.tool_invocations >= run.budget.tools:
                raise StopRun("budget_exhausted", "tool_limit")
            usage.tool_invocations += 1
            key = uuid4()
            await event("tool_started", tool=name, id=str(key))
            timer = perf_counter()
            try:
                async with asyncio.timeout(10):
                    reply = await session.call_tool(name, arguments)
                if reply.isError or not reply.structuredContent:
                    raise ValueError
                payload = reply.structuredContent
                if len(json.dumps(payload)) > 100_000:
                    raise ValueError
                result = ToolResult.model_validate(payload)
                if result.tool != name:
                    raise ValueError
            except TimeoutError:
                result = ToolResult(tool=name, status="error", error="Tool timeout", ms=(perf_counter()-timer)*1000)
            except (ValueError, ValidationError):
                result = ToolResult(tool=name, status="error", error="Invalid tool arguments or response", ms=(perf_counter()-timer)*1000)
            except Exception:
                result = ToolResult(tool=name, status="error", error="Tool session unavailable", ms=(perf_counter()-timer)*1000)
            # Retain only allowlisted typed fields of verified tool calls; rejected inputs may contain arbitrary text.
            clean_arguments = {field: arguments["query"][field] for field in ("period","previous","offset","limit","finding_id","status","balanced")
                               if field in arguments["query"]} if result.status == "ok" else {}
            await asyncio.to_thread(self.store.log_tool, run.id, key, clean_arguments, result)
            outputs.append((key, result))
            usage.tool_ms += result.ms
            await event("tool_payload", id=str(key), bytes=len(result.model_dump_json().encode()))
            if result.findings or result.evidence:
                await event("evidence_collected", id=str(key), count=sum(
                    len(f.supporting_evidence)+len(f.contradictory_evidence) for f in result.findings
                ))
            if result.calculations:
                await event("financial_calculation_completed", id=str(key), count=len(result.calculations))
            if result.status == "error" or result.limitations:
                await event("limitation_identified", id=str(key), detail=result.error or "See the tool limitations.")
            observations.append({
                "id": str(key), "tool": name, "status": result.status, "error": result.error, "data": {
                    field: result.data[field] for field in ("statuses","total","next_offset") if field in result.data
                },
                "calculations": result.calculations,
                "findings": [{"id": f.finding_id, "status": f.status, "type": f.subtype,
                              "category": f.category, "root": f.root_cause_code,
                              "evidence_count": len(f.supporting_evidence), "contradictory_count": len(f.contradictory_evidence),
                              "evidence_refs": [item["ref"] for item in evidence_for_model(f)],
                              **({"evidence": evidence_for_model(f)} if name == "retrieve_supporting_evidence" else {}),
                              "contradictory_refs": [f"{e.entity}:{e.record_id}" for e in f.contradictory_evidence[:2]],
                              "exposure": [{"class": x.classification,"amount": str(x.amount)} for x in f.exposure]}
                             for f in result.findings],
            })
            return result

        try:
            if run.id in self.cancelled:
                raise asyncio.CancelledError
            async with asyncio.timeout(run.budget.seconds):
                await transition("planning")
                async with mcp_session(self.settings, run.context) as (session, tools):
                    await event("tools_discovered", count=len(tools))
                    await transition("investigating")
                    if run.mode == "deterministic_demo":
                        focus, plan = demo_plan(run.objective, run.context.scope.categories)
                        await event("objective_interpreted", focus=focus)
                        if not plan:
                            raise StopRun("completed_with_limitations", "objective_outside_programmed_scope")
                        await event("plan_summarized", actions=plan, policy="programmed")
                        if focus in {"margin", "procurement", "expense"}:
                            topic = {"margin":"contribution","procurement":"pricing","expense":"settlement"}[focus]
                            hypotheses.append(Hypothesis(id=topic, question=QUESTIONS[topic], status="under_investigation"))
                            await event("hypothesis_proposed", topic=topic, question=QUESTIONS[topic])
                        used = 0
                        analysis_period = None
                        for name in plan:
                            if used >= run.budget.steps:
                                raise StopRun("budget_exhausted", "decision_step_limit")
                            used += 1
                            query = {"limit": 5}
                            if analysis_period and name in ("analyze_promotion_performance", "analyze_fulfillment_cost_variance"):
                                query["period"] = analysis_period
                            operation = await invoke(session, tools, name, {"query": query})
                            if operation and "margin_gross_cogs" in operation.calculations:
                                analysis_period = operation.data["current"]
                        margin_result = next((result for _, result in outputs if "margin_gross_cogs" in result.calculations), None)
                        if (margin_result and "procurement" in run.context.scope.categories
                                and Decimal(margin_result.calculations["margin_gross_cogs"]) != 0
                                and used < run.budget.steps):
                            await event("decision_summarized", action="inspect_supplier_pricing_after_cogs_bridge")
                            procurement = await invoke(session, tools, "analyze_purchase_price_variance", {"query": {}})
                            used += 1
                            if procurement and procurement.calculations and used < run.budget.steps:
                                used += 1
                                await event("decision_summarized", action="inspect_contract_compliance_after_price_bridge")
                                await invoke(session, tools, "detect_procurement_anomalies",
                                             {"query": {"period": analysis_period, "limit": 4}})
                        if analysis_period and used < run.budget.steps:
                            used += 1
                            await invoke(session, tools, "analyze_promotion_performance",
                                         {"query": {"period": analysis_period, "limit": 2, "status": "legitimate_activity"}})
                        first = next((finding for _, result in outputs for finding in result.findings
                                      if finding.status == "supported_candidate"), None)
                        if first and used < run.budget.steps:
                            await invoke(session, tools, "retrieve_supporting_evidence", {"query":{"finding_id":first.finding_id}})
                    else:
                        focus, domains = objective_domains(run.objective)
                        await event("objective_interpreted", focus=focus)
                        topics = {"expense": "settlement", "procurement": "pricing", "margin": "promotion"}
                        for topic in dict.fromkeys([*(topics[domain] for domain in domains),
                                                    *(["contribution"] if focus == "margin_variance" else [])]):
                            hypotheses.append(Hypothesis(id=topic, question=QUESTIONS[topic], status="under_investigation"))
                            await event("hypothesis_proposed", topic=topic, question=QUESTIONS[topic])
                        async with OpenAIProvider(self.settings) as provider:
                            for _ in range(run.budget.steps):
                                live_gaps = outstanding(run.objective, outputs)
                                if focus != "general" and not live_gaps:
                                    break
                                remaining = run.budget.seconds - (perf_counter()-start)
                                if remaining <= 12:
                                    raise StopRun("budget_exhausted", "synthesis_reserve")
                                if usage.tool_invocations >= run.budget.tools:
                                    raise StopRun("budget_exhausted", "tool_limit")
                                offered = relevant_tools(live_gaps, tools) if focus != "general" else tools
                                if (focus != "general" and any(r.findings for _, r in outputs)
                                        and not any(r.tool == "retrieve_supporting_evidence" for _, r in outputs)):
                                    offered = {**offered, "retrieve_supporting_evidence": tools["retrieve_supporting_evidence"]}
                                schema = deepcopy(DECISION_TOOL)
                                schema["parameters"]["$defs"]["Action"]["properties"]["tool"]["enum"] = list(offered)
                                async with asyncio.timeout(remaining-10):
                                    name, arguments = await provider.decide(
                                        run.objective, run.context.model_dump(mode="json"),
                                        [schema], observations, usage, telemetry=event,
                                        planning={"catalog": catalog_prompt(offered), "remaining_tools": run.budget.tools-usage.tool_invocations,
                                                  "remaining_seconds": int(remaining), "evidence_gaps": live_gaps},
                                    )
                                usage.decisions += 1
                                try:
                                    if name != "investigation_decision":
                                        raise ValueError
                                    decision = Decision.model_validate(arguments)
                                except (ValueError, ValidationError):
                                    await event("decision_rejected", reason="invalid_decision")
                                    continue
                                if decision.outside_scope:
                                    raise StopRun("completed_with_limitations", "outside_scope_or_no_evidence")
                                capacity = run.budget.tools - usage.tool_invocations
                                batch = []
                                for action in decision.calls[:capacity]:
                                    if action.tool not in offered:
                                        await event("tool_rejected", reason="outside_current_evidence_plan")
                                        continue
                                    query = action.query.model_dump(mode="json", exclude_none=True, exclude_defaults=True)
                                    if action.query.status is None and action.query.offset == 0:
                                        query["balanced"] = True
                                    batch.append((action.tool, {"query": query}))
                                actions = [tool for tool, _ in batch]
                                await event("decision_summarized", actions=actions, action=", ".join(actions) or "evaluate current evidence")
                                if batch:
                                    # A finding reference is eligible only when returned in an earlier decision.
                                    known_ids = {f.finding_id for _, result in outputs for f in result.findings}
                                    independent = []
                                    for tool, args in batch:
                                        reference_id = args["query"].get("finding_id")
                                        if reference_id is not None and (not isinstance(reference_id, str) or reference_id not in known_ids):
                                            await event("tool_rejected", reason="finding_requires_prior_result")
                                            continue
                                        independent.append((tool,args))
                                    await asyncio.gather(*(invoke(session, tools, tool, args) for tool,args in independent))
                                live_gaps = outstanding(run.objective, outputs)
                                if focus != "general" and not live_gaps:
                                    break
                                if decision.finish:
                                    if live_gaps or not any(r.status == "ok" for _,r in outputs):
                                        raise StopRun("completed_with_limitations", "objective_evidence_incomplete")
                                    break
                            else:
                                raise StopRun("budget_exhausted", "decision_step_limit")
                    await transition("evaluating")
                    await transition("synthesizing")
                    has_error = any(r.status == "error" for _, r in outputs)
                    state = "completed_with_limitations" if has_error or not outputs else "completed"
                    reason = "tool_limitations" if has_error else "evidence_collection_ended"
        except asyncio.CancelledError:
            state, reason = ("failed", "backend_shutdown") if self.closing else ("cancelled", "user_cancelled")
        except (Exception, BaseExceptionGroup) as exc:
            outcome = controlled_failure(exc)
            state, reason = outcome or (
                ("failed", "mcp_session_failure") if isinstance(exc, BaseExceptionGroup)
                else ("failed", "investigation_unavailable")
            )
            if state == "cancelled" and self.closing:
                state, reason = "failed", "backend_shutdown"
        self.finalizing.add(run.id)
        # Transport cleanup can wrap a user cancellation as a closed stdio stream.
        # The explicit cancellation request determines the persisted terminal state.
        if run.id in self.cancelled:
            state, reason = ("failed", "backend_shutdown") if self.closing else ("cancelled", "user_cancelled")
        for hypothesis in hypotheses:
            if hypothesis.status == "under_investigation":
                adjudicate(hypothesis, [finding for _, result in outputs for finding in result.findings
                                       if related(hypothesis.id, finding)])
                await event(f"hypothesis_{hypothesis.status}", topic=hypothesis.id)
        synthesis = perf_counter()
        report = build_report(run, state, reason, outputs, priority, usage,
                              round((perf_counter()-start)*1000, 2), hypotheses)
        report.limitations.extend(live_gaps if run.mode == "live_ai" else [])
        report.usage.synthesis_ms = round((perf_counter()-synthesis)*1000, 2)
        await asyncio.to_thread(self.store.transition, run.id, state, report)
