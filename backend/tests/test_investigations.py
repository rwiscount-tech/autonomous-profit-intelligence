import asyncio
import json
import os
from datetime import date
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from openai import AsyncOpenAI
from pydantic import SecretStr, ValidationError
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.analytics.contracts import Period, Scope
from app.config import Settings
from app.database import create_database_engine
from app.investigations.client import mcp_session
from app.investigations.contracts import Budget, Context, FLAGSHIP, Start, Usage
from app.investigations.policy import demo_plan
from app.investigations.provider import OpenAIProvider, ProviderBudget, ProviderFailure
from app.main import create_app


def test_scope_budget_and_programmed_financial_routing():
    with pytest.raises(ValidationError):
        Budget(steps=13)
    with pytest.raises(ValidationError):
        Start(objective="short")
    assert demo_plan(FLAGSHIP, Scope().categories)[0] == "margin"
    assert demo_plan("Explain why the sky appears blue.", Scope().categories)[1] == []
    assert demo_plan("Review recurring expense payments.", Scope().categories)[1][1] == "detect_expense_anomalies"


def test_openai_sdk_sends_allowlisted_functions_and_reads_usage():
    async def run():
        def handle(request):
            content = json.loads(request.content)
            assert request.url.path == "/v1/responses"
            assert not content["store"]
            assert not content["parallel_tool_calls"]
            assert content["tools"] == []
            return httpx.Response(200, json={
                "id": "resp_test", "object": "response", "status": "completed",
                "created_at": 0, "model": "test-model",
                "output": [{"type":"function_call","name":"analyze_margin_variance",
                            "arguments":"{\"query\":{}}","call_id":"call_test"}],
                "usage": {"input_tokens": 310, "output_tokens": 25, "total_tokens": 335},
            })
        settings = Settings(openai_api_key=SecretStr("local-provider-test"), investigation_model="test-model")
        async with OpenAIProvider(settings) as provider:
            await provider.client.close()
            provider.client = AsyncOpenAI(api_key="local-provider-test", max_retries=0,
                                          http_client=httpx.AsyncClient(transport=httpx.MockTransport(handle)))
            usage = Usage()
            assert await provider.decide(FLAGSHIP, {}, [], [], usage) == ("analyze_margin_variance", {"query":{}})
            assert (usage.model_requests, usage.input_tokens, usage.output_tokens) == (1,310,25)
            assert usage.estimated_cost is None
    asyncio.run(run())


def test_provider_auth_failure_is_sanitized_and_cost_limit_preflights():
    async def run():
        settings = Settings(openai_api_key=SecretStr("local-provider-test"))
        async with OpenAIProvider(settings) as provider:
            await provider.client.close()
            provider.client = AsyncOpenAI(api_key="local-provider-test", max_retries=0,
                                          http_client=httpx.AsyncClient(transport=httpx.MockTransport(
                                              lambda req: httpx.Response(401, json={"error":{"message":"private upstream details"}}))))
            usage = Usage()
            with pytest.raises(ProviderFailure, match="^openai_authentication_check_key$"):
                await provider.decide(FLAGSHIP, {}, [], [], usage)
            assert usage.model_requests == 1
        async with OpenAIProvider(settings.model_copy(update={
            "investigation_input_per_million": 100, "investigation_output_per_million": 100,
        })) as provider:
            await provider.client.close()
            def unexpected(request):
                pytest.fail("Cost preflight must precede HTTP")
            provider.client = AsyncOpenAI(api_key="local-provider-test", max_retries=0,
                                          http_client=httpx.AsyncClient(transport=httpx.MockTransport(unexpected)))
            with pytest.raises(ProviderBudget, match="estimated_cost_limit"):
                await provider.decide(FLAGSHIP, {}, [], [], Usage())
    asyncio.run(run())


def test_actual_mcp_discovery_and_server_input_validation():
    async def run():
        context = Context(scope=Scope(), period=Period(start=date(2024,1,1), end=date(2025,1,1)),
                          fingerprint="0"*64)
        settings = Settings(enterprise_reader_password=SecretStr(os.environ["ENTERPRISE_READER_PASSWORD"]))
        async with mcp_session(settings, context) as (session, tools):
            assert 12 <= len(tools) <= 18
            assert "retrieve_supporting_evidence" in tools
            assert "calculate_financial_impact" in tools
            assert all(tool.outputSchema for tool in tools.values())
            result = await session.call_tool("get_enterprise_overview", {"query":{"limit":100}})
            assert result.isError
    asyncio.run(run())


def test_actual_investigation_grants_and_missing_openai_key():
    base = Settings()
    if not base.postgres_db.endswith("_phase2_test"):
        pytest.fail("Use the dedicated Phase 2/4 test database")
    for role, password in (
        ("profit_app", os.environ["ENTERPRISE_APP_PASSWORD"]),
        ("profit_reader", os.environ["ENTERPRISE_READER_PASSWORD"]),
    ):
        settings = base.model_copy(update={"postgres_user":role, "postgres_password":SecretStr(password),
                                           "openai_api_key":None})
        engine = create_database_engine(settings)
        with engine.connect() as db:
            assert db.scalar(text("SELECT current_user")) == role
            assert not db.scalar(text("SELECT rolsuper FROM pg_roles WHERE rolname=current_user"))
            assert db.scalar(text("SELECT count(*) FROM enterprise.analytics_dataset")) == 0
            with pytest.raises(DBAPIError) as denied, db.begin_nested():
                db.execute(text("UPDATE enterprise.sale SET quantity=quantity"))
            assert denied.value.orig.sqlstate == "42501"
            if role == "profit_reader":
                with pytest.raises(DBAPIError) as denied, db.begin_nested():
                    db.execute(text("SELECT count(*) FROM investigation.run"))
                assert denied.value.orig.sqlstate == "42501"
            else:
                assert db.scalar(text("SELECT has_table_privilege(current_user,'investigation.run','INSERT')"))
        engine.dispose()
    with TestClient(create_app(settings.model_copy(update={
        "postgres_user":"profit_app", "postgres_password":SecretStr(os.environ["ENTERPRISE_APP_PASSWORD"])
    }))) as client:
        capabilities = client.get("/api/v1/investigations/capabilities")
        assert capabilities.status_code == 200
        payload = capabilities.json()
        assert not payload["live_available"]
        assert payload["objectives"]["Margin Deterioration Investigation"] == (
            "Investigate why contribution profitability declined disproportionately to revenue in 2024. "
            "Identify the underlying financial drivers, distinguish legitimate business changes from avoidable "
            "inefficiencies, and prioritize management actions supported by financial evidence."
        )
        response = client.post("/api/v1/investigations", json={"objective":FLAGSHIP,"mode":"live_ai"})
        assert response.status_code == 409
        assert "OPENAI_API_KEY" in response.json()["error"]["message"]
        assert client.get(f"/api/v1/investigations/{uuid4()}").status_code == 404


def test_final_report_links_only_results_from_this_investigation():
    from datetime import UTC, datetime

    from app.investigations.contracts import Run, ToolResult
    from app.investigations.report import build_report

    period = Period(start=date(2024,1,1), end=date(2025,1,1))
    now = datetime.now(UTC)
    item = Run(id=uuid4(), objective=FLAGSHIP, mode="live_ai", state="investigating",
               context=Context(scope=Scope(), period=period, fingerprint="f"*64),
               budget=Budget(), model="test", created_at=now, updated_at=now)
    identifier = uuid4()
    found = ToolResult(tool="analyze_margin_variance", status="ok", calculations={
        "prior_net_sales":"100", "current_net_sales":"99", "prior_contribution":"50", "current_contribution":"40",
    })
    report = build_report(item,"completed","evidence_collection_ended",[(identifier,found)],
                          [str(uuid4())],Usage(),1,[])
    assert set(report.calculations) == {str(identifier)}
    assert "USD -10.00" in report.summary
    assert not report.financial_exposure


def test_compact_decision_and_objective_completion():
    from app.investigations.planning import Decision, objective_domains, outstanding
    from app.investigations.contracts import ToolResult

    decision = Decision.model_validate({
        "calls": [{"tool":"analyze_margin_variance","query":{}},
                  {"tool":"analyze_promotion_performance","query":{"status":"legitimate_activity"}}],
    })
    assert len(decision.calls) == 2
    with pytest.raises(ValidationError):
        Decision(calls=decision.calls * 2)
    assert objective_domains(FLAGSHIP) == ("margin_variance", ("margin",))
    output = ToolResult(tool="analyze_margin_variance",status="ok",calculations={"margin_gross_cogs":"10"})
    gaps = outstanding(FLAGSHIP, [(uuid4(),output)])
    assert any("competing explanation" in gap for gap in gaps)
    assert any("contradictory" in gap for gap in gaps)
    assert all("Reconcile net sales" not in gap for gap in gaps)


def test_comparison_requires_both_windows_and_preserves_explicit_dates():
    from app.investigations.contracts import Query
    from app.investigations.mcp_server import comparison_windows

    scope = Period(start=date(2023,1,1), end=date(2025,1,1))
    past, current = comparison_windows(scope, Query())
    assert past.end == current.start == date(2024,1,1)
    with pytest.raises(ValueError, match="Both windows"):
        comparison_windows(scope, Query(period=current))
    assert comparison_windows(scope, Query(previous=past,period=current)) == (past,current)


def test_live_tool_catalog_focuses_on_remaining_evidence():
    from app.investigations.planning import relevant_tools
    catalog = dict.fromkeys(("analyze_margin_variance","analyze_promotion_performance",
                            "analyze_fulfillment_cost_variance","detect_expense_anomalies"))
    options = relevant_tools(["Evaluate legitimate margin explanations with contradictory evidence."],catalog)
    assert set(options) == {"analyze_promotion_performance","analyze_fulfillment_cost_variance"}
