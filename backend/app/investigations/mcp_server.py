"""Private, scoped stdio server. Its database login has only SELECT grants."""

import os
import asyncio
from datetime import date
from time import perf_counter

from mcp.server.fastmcp import FastMCP

from app.analytics.baseline import DETECTORS, configure_read_only, dataset_metadata, validate_period, value
from app.analytics.contracts import Category, ComparisonRequest, Period, Status
from app.analytics.finance import Recurrence, Scenario, ZERO, model_opportunity
from app.analytics.variance import cohort_rows, group_rows, margin_bridge, price_rows, procurement_bridge, summarize
from app.config import Settings
from app.database import create_database_engine
from app.enterprise import overview_for_enterprise

from .contracts import Context, Query, ToolResult


class ScenarioQuery(Query):
    scenario: Scenario
    recurrence: Recurrence | None = None


def comparison_windows(period, query):
    if query.period and query.previous:
        return query.previous, query.period
    if query.period or query.previous:
        raise ValueError("Both windows are required for explicit comparisons")
    try:
        split = period.end.replace(year=period.end.year - 1)
        start = split.replace(year=split.year - 1)
    except ValueError:
        split = date(period.end.year - 1, period.end.month, 28)
        start = split.replace(year=split.year - 1)
    if start < period.start:
        split = period.start + (period.end - period.start) // 2
        start = period.start
    return Period(start=start, end=split), Period(start=split, end=period.end)


def build_server(context, engine):
    server = FastMCP("Profit intelligence analytical tools")
    known = {}
    computed = {}

    def register(name, description, operation, query_type=Query):
        def invoke(query: Query) -> ToolResult:
            timer = perf_counter()
            try:
                with engine.connect() as db:
                    db = configure_read_only(db)
                    db.exec_driver_sql("SET LOCAL statement_timeout = '8s'")
                    metadata = dataset_metadata(db)
                    if metadata["fingerprint"] != context.fingerprint:
                        raise ValueError("The dataset changed during execution")
                    period = query.period or context.period
                    for window in (period, query.previous):
                        if window is None:
                            continue
                        validate_period(window, metadata)
                        if not context.period.start <= window.start < window.end <= context.period.end:
                            raise ValueError("Window is outside the authorized period")
                    result = operation(db, metadata, period, query)
                envelope = ToolResult(tool=name, status="ok", ms=round((perf_counter()-timer)*1000, 2), **result)
                if len(envelope.model_dump_json().encode()) > 96_000:
                    raise ValueError("Result exceeds the tool response limit. Use a smaller page.")
                return envelope
            except ValueError as exc:
                # Never serialize exception text from validators or database drivers.
                return ToolResult(tool=name, status="error", error=(str(exc) if str(exc) in {"Both windows are required for explicit comparisons", "Window is outside the authorized period", "Category outside scope", "Discover a finding before requesting it", "Finding outside context"} else "Invalid scope, input, or result size."),
                                  ms=round((perf_counter()-timer)*1000, 2))
            except Exception:
                return ToolResult(tool=name, status="error", error="The analytical operation was unavailable.",
                                  ms=round((perf_counter()-timer)*1000, 2))

        async def dispatch(query: Query) -> ToolResult:
            return await asyncio.to_thread(invoke, query)

        dispatch.__annotations__["query"] = query_type
        server.tool(name=name, description=description, structured_output=True)(dispatch)

    def enterprise(db, metadata, period, query):
        result = {"period": period.model_dump(mode="json"), "currency": metadata["currency"]}
        if (period.start, period.end) == (metadata["start_date"], metadata["end_date"]) and not any(
            (context.scope.entities.vendors, context.scope.entities.products, context.scope.entities.stores)
        ) and set(context.scope.categories) == set(Category):
            result.update(overview_for_enterprise(db, metadata).model_dump(mode="json", exclude_none=True))
        return {"data": result, "limitations": ["Enterprise totals are available for unfiltered full-dataset scope."]}

    def variance(category=None):
        def perform(db, metadata, period, query):
            if category and category not in context.scope.categories:
                raise ValueError("Category outside scope")
            previous, current = comparison_windows(context.period, query)
            required = {Category.MARGIN, Category.PROCUREMENT}
            if category is None and not required.issubset(context.scope.categories):
                raise ValueError("Enterprise variance requires margin and procurement scope")
            if category == Category.PROCUREMENT and context.scope.entities.stores:
                raise ValueError("Procurement has no store attribution")
            inputs = ComparisonRequest(previous=previous, current=current, entities=context.scope.entities)
            params = {
                "previous_start": inputs.previous.start, "previous_end": inputs.previous.end,
                "current_start": inputs.current.start, "current_end": inputs.current.end,
                "vendors": list(inputs.entities.vendors), "products": list(inputs.entities.products),
                "stores": list(inputs.entities.stores),
            }
            data = {"previous": previous.model_dump(mode="json"), "current": current.model_dump(mode="json")}
            lines = {}
            limitations = ["Compare equivalent seasonal windows before interpreting movements."]
            window_key = (previous.start, previous.end, current.start, current.end)
            if category != Category.PROCUREMENT:
                key = ("margin_comparison", *window_key)
                if key not in computed:
                    computed[key] = group_rows(cohort_rows(db, params, "product"))
                first, second = computed[key]
                baseline, latest = summarize(first), summarize(second)
                result = margin_bridge(first, second)
                data["margin_bridge"] = result.model_dump(mode="json")
                lines.update({"prior_net_sales": str(baseline.net_sales), "current_net_sales": str(latest.net_sales),
                              "prior_contribution": str(baseline.contribution_profit),
                              "current_contribution": str(latest.contribution_profit),
                              **{f"margin_{key}": str(value) for key,value in result.components.items()}})
            if category != Category.MARGIN and not inputs.entities.stores:
                key = ("procurement_comparison", *window_key)
                if key not in computed:
                    computed[key] = procurement_bridge(*group_rows(price_rows(db, params)))
                result = computed[key]
                data["procurement_bridge"] = result.model_dump(mode="json")
                lines.update({f"procurement_{key}": str(value) for key,value in result.components.items()})
                limitations.append("Procurement covers only recorded merchandise invoices and order rates.")
            return {"data": data, "calculations": lines, "limitations": limitations}
        return perform

    def domain(category, predicate=lambda finding: True):
        def perform(db, metadata, period, query):
            if category not in context.scope.categories:
                raise ValueError("Category outside scope")
            entities = context.scope.entities
            if category == Category.EXPENSE and entities.products or category == Category.PROCUREMENT and entities.stores:
                raise ValueError("Entity attribution unavailable")
            key = (category, period.start, period.end)
            if key not in computed:
                computed[key] = DETECTORS[category](db, period, context.scope)
            findings, capped = computed[key]
            results = sorted((item for item in findings if predicate(item)
                              and context.period.start <= item.period.start < item.period.end <= context.period.end),
                             key=lambda item: (item.status != Status.SUPPORTED, -value(item), item.finding_id))
            if query.finding_id:
                if query.finding_id not in known:
                    raise ValueError("Discover a finding before requesting it")
                results = [item for item in results if item.finding_id == query.finding_id]
            if query.status:
                results = [item for item in results if item.status == query.status]
            end_offset = query.offset + min(query.limit, context.scope.limit_per_status)
            page = results[query.offset:end_offset]
            if query.balanced and query.offset == 0 and not query.status and not query.finding_id:
                size = min(query.limit, context.scope.limit_per_status)
                if size >= 2:
                    comparisons = [item for item in results if item.status == Status.LEGITIMATE][:max(1,size//3)]
                    if comparisons and all(item.status == Status.SUPPORTED for item in page):
                        page = page[:size-len(comparisons)] + comparisons
            present = [item.model_copy(update={
                "supporting_evidence": tuple(e for e in item.supporting_evidence if e.entity not in {"vendor", "product"}),
            }) for item in page]
            known.update({item.finding_id: item for item in present})
            return {"data": {"total": len(results), "next_offset": end_offset if end_offset < len(results) else None,
                             "statuses": {label.value: sum(item.status == label for item in results) for label in Status}},
                    "findings": present,
                    "limitations": ["Domain probe limit reached."] if capped else []}
        return perform

    def evidence(db, metadata, period, query):
        item = known.get(query.finding_id)
        if item is None or item.period.start >= period.end or item.period.end <= period.start:
            raise ValueError("Finding outside context")
        return {"findings": [item], "evidence": list((*item.supporting_evidence, *item.contradictory_evidence))}

    def scenario(db, metadata, period, query):
        item = known.get(query.finding_id)
        if item is None or item.status != Status.SUPPORTED or item.period.start >= period.end or item.period.end <= period.start:
            raise ValueError("Select an in-scope supported finding")
        from app.analytics.contracts import Classification
        loss = sum((part.amount for part in item.exposure if part.classification == Classification.LOSS), ZERO)
        if query.recurrence is not None:
            raise ValueError("Investigation tools require an independently established recurrence basis")
        result = model_opportunity(loss, query.scenario, one_time_obligation=True)
        return {"findings": [item], "data": result.model_dump(mode="json"),
                "calculations": {estimate.classification.value: str(estimate.amount) for estimate in result.estimates},
                "limitations": ["Scenario inputs are assumptions. Recovery remains conditional."]}

    register("get_enterprise_overview", "Get scoped reporting metadata and full enterprise totals when authorized.", enterprise)
    register("analyze_enterprise_financial_variance", "Compute comparable margin and procurement bridges. Supply both date windows or use the default pair.", variance())
    register("analyze_margin_variance", "Compare booked contribution and revenue by period with a reconciled driver bridge.", variance(Category.MARGIN))
    register("analyze_purchase_price_variance", "Compare recorded purchase costs and authorized price drivers across periods.", variance(Category.PROCUREMENT))
    register("detect_expense_anomalies", "Page duplicate invoice, service scope and actual settlement findings with evidence.", domain(Category.EXPENSE))
    register("compare_invoice_records", "Inspect a previously discovered invoice comparison or page scoped invoice comparisons.", domain(Category.EXPENSE, lambda f: f.subtype != "payment_allocation"))
    register("analyze_payment_allocations", "Distinguish allocated cash above a payable from legitimate installments.", domain(Category.EXPENSE, lambda f: f.subtype == "payment_allocation"))
    register("analyze_recurring_expenses", "Review scoped service overlaps and their allowance for posted credits.", domain(Category.EXPENSE, lambda f: f.root_cause_code in {"duplicate_service_scope","distinct_obligation","credited_overlap"}))
    register("detect_procurement_anomalies", "Page effective order-date price compliance and examine approved exceptions.", domain(Category.PROCUREMENT))
    register("compare_invoice_to_contract", "Inspect linked invoice lines, applicable rates, tiers, exceptions, and cash versus outstanding exposure.", domain(Category.PROCUREMENT))
    register("analyze_volume_discount_compliance", "Review missed order-line tiers using actual eligible quantities.", domain(Category.PROCUREMENT, lambda f: f.subtype == "volume_tier_compliance"))
    register("analyze_promotion_performance", "Assess promotional approvals, fixed-unit policy variances, and booked negative contribution comparisons.", domain(Category.MARGIN, lambda f: f.subtype == "promotion_discount"))
    register("analyze_fulfillment_cost_variance", "Review booked versus approved delivery cost and peer comparisons.", domain(Category.MARGIN, lambda f: f.subtype.startswith("fulfillment")))
    register("retrieve_supporting_evidence", "Retrieve bounded source references for an already discovered finding identifier.", evidence)
    register("calculate_financial_impact", "Model one-time recovery from recorded cash loss using explicit timing and recovery assumptions.", scenario, ScenarioQuery)
    return server


if __name__ == "__main__":
    context = Context.model_validate_json(os.environ["INVESTIGATION_CONTEXT"])
    build_server(context, create_database_engine(Settings())).run(transport="stdio")
