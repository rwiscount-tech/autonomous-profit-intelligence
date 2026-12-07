import asyncio
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.analytics.contracts import Period, Scope
from app.config import Settings
from app.investigations import orchestrator
from app.investigations.contracts import Budget, Context, Run
from app.investigations.planning import Decision
from app.investigations.provider import ProviderFailure
from evaluation.score import classify


class RecordingStore:
    def __init__(self):
        self.events = []
        self.tools = []
        self.report = None

    def append(self, identifier, kind, **data):
        self.events.append((kind, data))

    def transition(self, identifier, state, report=None):
        if report:
            self.report = report

    def log_tool(self, identifier, key, arguments, result):
        self.tools.append((arguments, result))


def sample_run(mode, steps=4):
    timestamp = datetime.now(UTC)
    return Run(id=uuid4(), mode=mode, objective="Investigate recorded expense payments.", state="created",
               context=Context(fingerprint="b"*64, scope=Scope(),
                               period=Period(start=date(2024, 1, 1), end=date(2025, 1, 1))),
               model="stub" if mode == "live_ai" else None, budget=Budget(steps=steps), created_at=timestamp, updated_at=timestamp)


def test_untrusted_record_fields_are_not_instruction_inputs():
    record = SimpleNamespace(entity="invoice", record_id=uuid4(), classification="supporting", fields={
        "quantity": "3", "allocated_cash": "215.25", "description": "EVIDENCE-NOTE",
        "supplier_note": "UNTRUSTED-NOTE", "booked_amount": "NOT-A-NUMBER",
    })
    finding = SimpleNamespace(supporting_evidence=[record], contradictory_evidence=[])
    context = orchestrator.evidence_for_model(finding)
    assert context[0]["fields"] == {"quantity": "3", "allocated_cash": "215.25"}
    with pytest.raises(ValidationError):
        Decision.model_validate({"calls": [], "calculations": {"unsupported_assertion": "100"}})


@pytest.mark.parametrize(("failure", "state", "termination"), [
    ("timeout", "completed_with_limitations", "tool_limitations"),
    ("invalid", "completed_with_limitations", "tool_limitations"),
    ("transport", "failed", "investigation_unavailable"),
    ("provider", "failed", "openai_provider_timeout"),
    ("budget", "budget_exhausted", "decision_step_limit"),
])
def test_failures_have_terminal_dispositions_and_no_financial_assertion(monkeypatch, failure, state, termination):
    class Session:
        async def call_tool(self, name, arguments):
            if failure == "timeout":
                raise TimeoutError
            if failure == "invalid":
                return SimpleNamespace(isError=False, structuredContent={"missing_schema": True})
            return SimpleNamespace(isError=False, structuredContent={"tool": name, "status": "ok"})

    @asynccontextmanager
    async def mcp(settings, context):
        if failure == "transport":
            raise OSError("synthetic process failure")
        yield Session(), dict.fromkeys(("get_enterprise_overview", "detect_expense_anomalies",
                                         "analyze_payment_allocations", "retrieve_supporting_evidence"),
                                       SimpleNamespace(description="Read-only analytical operation"))

    class Provider:
        def __init__(self, settings):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return False

        async def decide(self, *args, **kwargs):
            raise ProviderFailure("openai_provider_timeout")

    monkeypatch.setattr(orchestrator, "mcp_session", mcp)
    monkeypatch.setattr(orchestrator, "OpenAIProvider", Provider)
    store = RecordingStore()
    run = sample_run("live_ai" if failure == "provider" else "deterministic_demo",
                     steps=1 if failure == "budget" else 4)
    asyncio.run(orchestrator.Manager(Settings(openai_api_key=None), store).execute(run))
    assert (store.report.status, store.report.termination) == (state, termination)
    assert store.report.financial_exposure == {}
    assert store.report.usage.model_requests == 0
    if failure in {"timeout", "invalid"}:
        assert store.tools and all(not arguments and item.status == "error" for arguments, item in store.tools)


def test_explicit_cancellation_finishes_with_persisted_terminal_status(monkeypatch):
    async def exercise():
        opened = asyncio.Event()

        @asynccontextmanager
        async def mcp(settings, context):
            opened.set()
            await asyncio.Future()
            yield

        monkeypatch.setattr(orchestrator, "mcp_session", mcp)
        store = RecordingStore()
        manager = orchestrator.Manager(Settings(openai_api_key=None), store)
        run = sample_run("deterministic_demo")
        manager.launch(run)
        await opened.wait()
        task = manager.tasks[run.id]
        assert manager.cancel(run.id)
        await task
        assert store.report.status == "cancelled"
        assert store.report.termination == "user_cancelled"
        assert not store.report.findings

    asyncio.run(exercise())


def test_empty_classification_denominators_are_undefined():
    result = classify({}, set())
    assert result["tp"] == result["tn"] == 0
    assert result["precision"] is None and result["recall"] is None


def test_public_evaluation_export_excludes_case_and_unapproved_metadata():
    from evaluation.public_summary import export

    counts = {"tp": 1, "fp": 0, "fn": 0, "tn": 1, "precision": 1, "recall": 1,
              "financial_mae_usd_all_genuine": "0.00", "case_references": ["private-record"]}
    sample = {"n": 3, "median_ms": 12.0, "raw_trace": "private-trace"}
    result = export({
        "population": {"genuine": 1, "benign": 1, "ambiguous": 0},
        "supported": counts, "verified": counts, "accepted_findings": 1, "traceable_verified_findings": 1,
        "unsupported_verified_findings": 0, "unadjudicated_verified_findings": 0,
        "duplicate_eligible_economic_keys": 0, "portfolio_aggregation_error_usd": "0.00",
        "performance": {key: sample for key in ("overview", "portfolio", "investigation_margin", "private")},
        "cases": [{"source": "private-record"}],
    })
    assert "private" not in str(result)
    assert result["verified"]["tp"] == 1
