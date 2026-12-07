import os
from collections import Counter
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import delete, select, text
from sqlalchemy.exc import DBAPIError

from app.config import Settings
from app.database import create_database_engine
from app.enterprise_schema_v1 import dataset
from app.main import create_app
from app.investigations.schema_v1 import event, execution, run
from app.portfolio.schema_v1 import approval, opportunity, proposal, simulation, verification
from app.portfolio.service import exposure_relation
from synthetic import storage
from synthetic.config import Config
from synthetic.records import TABLES


@pytest.fixture()
def client(monkeypatch,tmp_path):
    settings = Settings()
    if not settings.postgres_db.endswith("_phase2_test"):
        pytest.fail("Use the dedicated test database")
    engine = create_database_engine(settings)
    monkeypatch.setattr(storage,"MANIFESTS",tmp_path)
    with engine.begin() as db:
        assert storage.dataset_row(db) is None
        fingerprint = storage.persist(db,Config(profile="small",seed=50419))["fingerprint"]
    try:
        app_settings = settings.model_copy(update={
            "postgres_user":"profit_app","postgres_password":SecretStr(os.environ["ENTERPRISE_APP_PASSWORD"]),
            "openai_api_key":None,
        })
        with TestClient(create_app(app_settings)) as http:
            yield http
        for role, env_key in (("profit_app","ENTERPRISE_APP_PASSWORD"),("profit_reader","ENTERPRISE_READER_PASSWORD")):
            auth = settings.model_copy(update={"postgres_user":role,"postgres_password":SecretStr(os.environ[env_key])})
            restricted = create_database_engine(auth)
            with restricted.connect() as db:
                with pytest.raises(DBAPIError) as error, db.begin_nested():
                    db.execute(text("UPDATE enterprise.invoice SET reference=reference"))
                assert error.value.orig.sqlstate == "42501"
                operation = "SELECT id FROM investigation.verification" if role=="profit_reader" else (
                    "DELETE FROM investigation.remediation_approval WHERE false")
                with pytest.raises(DBAPIError) as error, db.begin_nested():
                    db.execute(text(operation))
                assert error.value.orig.sqlstate == "42501"
            restricted.dispose()
    finally:
        with engine.begin() as db:
            keys = select(opportunity.c.id).where(opportunity.c.fingerprint==fingerprint)
            proposals = select(proposal.c.id).where(proposal.c.opportunity_id.in_(keys))
            for table in (approval,simulation):
                db.execute(delete(table).where(table.c.proposal_id.in_(proposals)))
            db.execute(delete(proposal).where(proposal.c.opportunity_id.in_(keys)))
            db.execute(delete(verification).where(verification.c.fingerprint==fingerprint))
            db.execute(delete(opportunity).where(opportunity.c.fingerprint==fingerprint))
            run_ids = select(run.c.id).where(run.c.context["fingerprint"].astext == fingerprint)
            for table in (event, execution):
                db.execute(delete(table).where(table.c.run_id.in_(run_ids)))
            db.execute(delete(run).where(run.c.id.in_(run_ids)))
            if storage.dataset_row(db)["fingerprint"]==fingerprint:
                db.execute(delete(dataset))
                for table in reversed(TABLES):
                    db.execute(delete(table))
        engine.dispose()


def assert_json(response, status=200):
    assert response.status_code==status, response.text
    return response.json()


def test_source_reconstruction_reconciliation_and_approval(client):
    baseline=assert_json(client.post("/api/v1/analytics/baseline/run",json={}))
    fingerprint=baseline["dataset_fingerprint"]
    candidates=[f for f in baseline["findings"] if f["status"]=="supported_candidate"]
    payload=[{"baseline":f,"fingerprint":fingerprint} for f in candidates]
    rejected_scope = assert_json(client.post("/api/v1/verifications", json={
        **payload[0], "baseline_period": {"start":"2000-01-01","end":"2000-02-01"},
    }))
    assert rejected_scope["outcome"] == "rejected" and rejected_scope["opportunity_id"] is None
    verified=assert_json(client.post("/api/v1/verifications/batch",json={"candidates":payload}))
    assert {f["original"]["category"] for f in verified if f["opportunity_id"]}=={"expense","procurement","margin"}
    assert all(f["opportunity_id"] and all(Decimal(x)==0 for x in f["discrepancies"].values()) for f in verified)
    initial=assert_json(client.get("/api/v1/opportunities"))
    again=assert_json(client.post("/api/v1/verifications/batch",json={"candidates":payload}))
    assert [f["id"] for f in again]==[f["id"] for f in verified]
    assert assert_json(client.get("/api/v1/opportunities"))["totals"]==initial["totals"]

    import copy
    bad=copy.deepcopy(payload[0])
    bad["baseline"]["supporting_evidence"][0]["record_id"]=str(uuid4())
    result=assert_json(client.post("/api/v1/verifications",json=bad))
    assert result["outcome"]=="rejected" and result["opportunity_id"] is None
    tampered=copy.deepcopy(payload[0])
    tampered["baseline"]["exposure"][0]["amount"]="400000"
    result=assert_json(client.post("/api/v1/verifications",json=tampered))
    assert result["outcome"]=="rejected" and result["recalculated"]
    wrong_label=copy.deepcopy(payload[0])
    wrong_label["baseline"]["exposure"][0]["classification"]="released_working_capital"
    assert assert_json(client.post("/api/v1/verifications",json=wrong_label))["outcome"]=="rejected"

    from collections import defaultdict
    expected=defaultdict(Decimal)
    for item in initial["items"]:
        if item["state"]=="eligible":
            for entry in item["exposures"]:
                expected[entry["classification"]]+=Decimal(entry["amount"])
    assert dict(expected)=={k:Decimal(v) for k,v in initial["totals"].items()}
    cash = next(item for item in initial["items"] if any(
        e["classification"]=="observed_historical_loss" and Decimal(e["amount"])>0 for e in item["exposures"]))
    link="/api/v1/opportunities/"+cash["id"]+"/scenario"
    assumptions={"name":"base","recovery_rate":"0.25","future_realization_rate":"0",
                 "implementation_cost":"2000.00","annual_operating_cost":"0","delay_months":0,"recovery_month":2}
    assert client.post(link,json={}).status_code==422
    result=assert_json(client.post(link,json=assumptions))
    assert any(i["classification"]=="estimated_first_year_net_benefit" and Decimal(i["amount"])<0
               for i in result["estimates"])
    assert client.post(link,json={**assumptions,"future_realization_rate":"0.5"}).status_code==422
    proposal_data={"opportunity_id":cash["id"],"scenario":assumptions}

    def create():
        return assert_json(client.post("/api/v1/remediations",json=proposal_data),201)
    def move(path,action,version=1,confirm=False):
        return client.post(path+"/transition",json={"version":version,"action":action,"reason":"Test decision","confirm":confirm})
    first=create()
    path="/api/v1/remediations/"+first["id"]
    assert client.post(path+"/simulate",json={"version":1,"confirm":True}).status_code==409
    assert_json(move(path,"submit"))
    assert move(path,"approve").status_code==409
    assert_json(move(path,"approve",confirm=True))
    assert move(path,"approve",confirm=True).status_code==409
    revised=assert_json(client.post(path+"/revise",json={"version":1,"scenario":assumptions,"reason":"Reapprove assumptions"}))
    assert revised["version"]==2 and revised["state"]=="draft"
    assert client.post(path+"/simulate",json={"version":1,"confirm":True}).status_code==409
    assert_json(move(path,"submit",2))
    assert_json(move(path,"approve",2,True))
    data={"version":2,"confirm":True}
    outcome=assert_json(client.post(path+"/simulate",json=data))
    assert outcome["simulation_only"] and outcome["realized_financial_benefit"] is None
    assert assert_json(client.post(path+"/simulate",json=data))==outcome
    audit=assert_json(client.get(path))
    assert len(audit["simulations"])==1 and len(audit["history"])==6
    assert Counter(e["actor"] for e in audit["history"])=={"Local demonstration user":6}

    other="/api/v1/remediations/"+create()["id"]
    assert_json(move(other,"submit"))
    assert_json(move(other,"reject"))
    assert client.post(other+"/simulate",json={"version":1,"confirm":True}).status_code==409
    duplicate="/api/v1/remediations/"+create()["id"]
    assert_json(move(duplicate,"submit"))
    assert_json(move(duplicate,"approve",confirm=True))
    assert client.post(duplicate+"/simulate",json={"version":1,"confirm":True}).status_code==409


def test_safe_overlap_identity():
    assert exposure_relation({"exposure_ids":["invoice:1","invoice_line:1"]},
                             {"exposure_ids":["invoice:1","invoice_line:2"]})=="partial_overlap"
    assert exposure_relation({"exposure_ids":["allocation:1"]},
                             {"exposure_ids":["allocation:2"]}) is None
    assert exposure_relation({"exposure_ids":["invoice:1"]},
                             {"exposure_ids":["invoice:1"]})=="conflicting_classification_or_amount"


def test_persisted_candidate_counts_and_cross_mode_reconciliation(client):
    from app.investigations.contracts import Context, Report, Start
    from app.investigations.store import Store

    path = "/api/v1/opportunities"
    start = assert_json(client.get(path))
    baseline = assert_json(client.post("/api/v1/analytics/baseline/run", json={}))
    assert assert_json(client.get(path))["outcomes"] == start["outcomes"]
    objective = "Investigate recurring expense charges and duplicate payments."
    created = assert_json(client.post("/api/v1/investigations", json={"objective": objective}), 202)
    assert client.get(f"/api/v1/investigations/{created['id']}/events").status_code == 200
    completed = assert_json(client.get(f"/api/v1/investigations/{created['id']}"))
    assert completed["state"] == "completed"
    report = Report.model_validate(completed["report"])
    supported = [finding for finding in report.findings if finding.status == "supported_candidate"]
    baseline_by_event = {tuple(f["exposure_ids"]): f for f in baseline["findings"]
                         if f["status"] == "supported_candidate"}
    finding = next(f for f in supported if f.exposure_ids in baseline_by_event)
    pending = assert_json(client.get(path))["outcomes"]["pending_verification"]
    assert pending == start["outcomes"]["pending_verification"] + len(supported)

    store = Store(client.app.state.database)
    live_id = uuid4()
    # Replay a controlled live-mode report through the same persisted verification entry point.
    # The genuine deterministic run above supplies the candidate, with no paid provider request.
    store.create(live_id, Start(objective=objective, mode="live_ai"),
                 Context.model_validate(completed["context"]), "controlled-provider")
    assert assert_json(client.get(path))["outcomes"]["pending_verification"] == pending
    store.transition(live_id, "completed", report.model_copy(
        update={"findings": [finding, finding], "finding_sources": {}}))
    assert assert_json(client.get(path))["outcomes"]["pending_verification"] == pending + 1

    verified = assert_json(client.post("/api/v1/verifications", json={
        "baseline": baseline_by_event[finding.exposure_ids], "fingerprint": baseline["dataset_fingerprint"],
    }))
    before = assert_json(client.get(path))
    identifiers = set()
    for identifier in (created["id"], str(live_id)):
        request = {"investigation_id": identifier, "candidate_id": finding.finding_id}
        result = assert_json(client.post("/api/v1/verifications", json=request))
        assert result["opportunity_id"] == verified["opportunity_id"]
        assert assert_json(client.post("/api/v1/verifications", json=request))["id"] == result["id"]
        identifiers.add(result["id"])
    after = assert_json(client.get(path))
    assert len(identifiers) == 2
    assert after["outcomes"]["pending_verification"] == pending - 1
    assert after["totals"] == before["totals"]
    assert after["unique_exposures"] == before["unique_exposures"]
    detail = assert_json(client.get(path + "/" + verified["opportunity_id"]))
    assert {row["investigation_id"] for row in detail["verifications"]} == {None, created["id"], str(live_id)}

    amended = dict(baseline_by_event[finding.exposure_ids])
    amended["exposure"] = [{**entry, "amount": "999999.00"} for entry in amended["exposure"]]
    rejected = assert_json(client.post("/api/v1/verifications", json={
        "baseline": amended, "fingerprint": baseline["dataset_fingerprint"],
    }))
    assert rejected["outcome"] == "rejected"
    statuses = assert_json(client.get(path))["outcomes"]
    assert statuses[verified["outcome"]] == after["outcomes"][verified["outcome"]] - 1
    assert statuses["rejected"] == after["outcomes"]["rejected"] + 1


def test_conditional_scenarios_and_approved_assumption_version(client):
    from app.analytics.finance import money

    api = "/api/v1"
    baseline = assert_json(client.post(api + "/analytics/baseline/run", json={}))
    shared = {"name": "base", "implementation_cost": "1000.00", "additional_costs": "20.00", "horizon_months": 6}
    cases = [
        ("preventable_outstanding_payment", {
            **shared, "kind": "payment_prevention", "preventable_rate": "1",
            "acknowledge_contingent_eligibility": True,
        }, "modeled_gross_payment_prevention", "modeled_net_cash_benefit", "preventable_rate"),
        ("observed_policy_variance", {
            **shared, "kind": "promotion_improvement", "eliminable_rate": "0.25",
            "demand_contribution_loss": "25000.00", "acknowledge_fixed_volume_basis": True,
        }, "conditional_gross_contribution_improvement", "modeled_net_contribution_improvement", "eliminable_rate"),
    ]
    for classification, assumptions, gross_label, net_label, rate in cases:
        finding = next(item for item in baseline["findings"] if item["status"] == "supported_candidate"
                       and any(entry["classification"] == classification for entry in item["exposure"]))
        verified = assert_json(client.post(api + "/verifications", json={
            "baseline": finding, "fingerprint": baseline["dataset_fingerprint"],
        }))
        exposure = sum(Decimal(entry["amount"]) for entry in verified["recalculated"]["exposure"]
                       if entry["classification"] == classification)
        endpoint = f"{api}/opportunities/{verified['opportunity_id']}/scenario"
        if classification == "observed_policy_variance":
            fulfillment = next(item for item in baseline["findings"] if item["status"] == "supported_candidate"
                               and item["subtype"] == "fulfillment_cost" and item["exposure"])
            cost = assert_json(client.post(api + "/verifications", json={
                "baseline": fulfillment, "fingerprint": baseline["dataset_fingerprint"],
            }))
            assert cost["opportunity_id"]
            assert client.post(f"{api}/opportunities/{cost['opportunity_id']}/scenario", json=assumptions).status_code == 422
        result = assert_json(client.post(endpoint, json=assumptions))
        values = {entry["classification"]: Decimal(entry["amount"]) for entry in result["estimates"]}
        expected = money(exposure * Decimal(assumptions[rate]))
        assert values[gross_label] == expected
        assert values[net_label] == expected - Decimal("1020") - Decimal(assumptions.get("demand_contribution_loss", "0"))
        assert Decimal(result["roi_pct"]) == money(values[net_label] * 100 / Decimal("1020"))
        assert not {"potential_one_time_recovery", "estimated_recurring_gross_savings"} & values.keys()
        zero = assert_json(client.post(endpoint, json={
            **assumptions, rate: "0", "implementation_cost": "0", "additional_costs": "0",
        }))
        assert zero["roi_pct"] is None
        assert Decimal(next(e["amount"] for e in zero["estimates"] if e["classification"] == gross_label)) == 0
        if classification == "observed_policy_variance":
            assert Decimal(next(e["amount"] for e in zero["estimates"] if e["classification"] == net_label)) < 0
        assert client.post(endpoint, json={**assumptions, rate: "1.01"}).status_code == 422
        for required in ("horizon_months", rate, next(k for k in assumptions if k.startswith("acknowledge_"))):
            assert client.post(endpoint, json={k: v for k,v in assumptions.items() if k != required}).status_code == 422

        draft = assert_json(client.post(api + "/remediations", json={
            "opportunity_id": verified["opportunity_id"], "scenario": assumptions,
        }), 201)
        path = f"{api}/remediations/{draft['id']}"
        def move(action, version):
            return assert_json(client.post(path + "/transition", json={
                "action": action, "version": version, "confirm": True, "reason": "Controlled scenario decision.",
            }))
        move("submit", 1)
        move("approve", 1)
        changed = {**assumptions, "additional_costs": "25.00"}
        revised = assert_json(client.post(path + "/revise", json={
            "version": 1, "reason": "Change modeled costs.", "scenario": changed,
        }))
        assert revised["state"] == "draft" and revised["version"] == 2
        assert client.post(path + "/simulate", json={"version": 1, "confirm": True}).status_code == 409
        assert client.post(path + "/simulate", json={"version": 2, "confirm": True}).status_code == 409
        move("submit", 2)
        move("approve", 2)
        payload = {"version": 2, "confirm": True}
        simulation = assert_json(client.post(path + "/simulate", json=payload))
        assert simulation["assumptions"] == changed
        assert simulation["realized_financial_benefit"] is None
        assert assert_json(client.post(path + "/simulate", json=payload)) == simulation


def test_partial_overlap_excludes_both_persisted_opportunities(client):
    from app.analytics.contracts import Finding
    from app.portfolio.service import reconcile

    baseline = assert_json(client.post("/api/v1/analytics/baseline/run", json={}))
    source = next(f for f in baseline["findings"] if f["status"] == "supported_candidate")
    verified = assert_json(client.post("/api/v1/verifications", json={
        "baseline": source, "fingerprint": baseline["dataset_fingerprint"],
    }))
    original = Finding.model_validate(verified["recalculated"])
    before = assert_json(client.get("/api/v1/opportunities"))
    overlapping = original.model_copy(update={"exposure_ids": original.exposure_ids + ("controlled:related_line",)})
    with client.app.state.database.begin() as db:
        other_id = reconcile(db, baseline["dataset_fingerprint"], overlapping, "verified")
    after = assert_json(client.get("/api/v1/opportunities"))
    assert after["unique_exposures"] == before["unique_exposures"] - 1
    assert after["excluded_overlap"] == before["excluded_overlap"] + 2
    assert after["totals"] == {}
    relationships = {item["id"]: item["relationships"] for item in after["items"]}
    assert relationships == {other_id: [verified["opportunity_id"]], verified["opportunity_id"]: [other_id]}


def test_overallocated_payment_is_not_evidence_of_historical_loss(client):
    from app.analytics.baseline import configure_read_only
    from app.analytics.contracts import Finding, Period
    from app.analytics.data import invoice_states
    from app.analytics.expense import analyze_payment_allocations

    baseline = assert_json(client.post("/api/v1/analytics/baseline/run", json={}))
    item = next(f for f in baseline["findings"] if f["subtype"] == "payment_allocation"
                and f["status"] == "supported_candidate")
    finding = Finding.model_validate(item)
    invoice_id = next(e.record_id for e in finding.supporting_evidence if e.entity == "invoice")
    owner = create_database_engine(Settings())
    with owner.begin() as db:
        db.execute(text("UPDATE enterprise.allocation SET amount=amount+1 WHERE invoice_id=:id"), {"id": invoice_id})
    owner.dispose()
    with client.app.state.database.connect() as connection:
        db = configure_read_only(connection)
        period = Period.model_validate(baseline["reporting_period"])
        row = invoice_states(db, [invoice_id], period)[invoice_id]
        result = analyze_payment_allocations(row, period, Decimal("1"))
        assert result.status == "insufficient_evidence"
        assert not result.exposure
    verification = assert_json(client.post("/api/v1/verifications", json={
        "baseline": item, "fingerprint": baseline["dataset_fingerprint"],
    }))
    assert verification["outcome"] == "insufficient_evidence"
    assert verification["opportunity_id"] is None


def test_procurement_verifies_all_lines_of_a_screened_invoice(client):
    baseline = assert_json(client.post("/api/v1/analytics/baseline/run", json={}))
    candidate = next(f for f in baseline["findings"] if f["category"] == "procurement"
                     and f["status"] == "supported_candidate")
    invoice_id = next(e["record_id"] for e in candidate["supporting_evidence"] if e["entity"] == "invoice")
    owner = create_database_engine(Settings())
    with owner.begin() as db:
        extra_id, order_line = uuid4(), uuid4()
        price = db.scalar(text("""
            INSERT INTO enterprise.purchase_line (id, purchase_order_id, term_id, quantity, unit_price)
            SELECT :order_line, pl.purchase_order_id, pl.term_id, 1, term.unit_price
            FROM enterprise.invoice_line il JOIN enterprise.purchase_line pl ON pl.id=il.purchase_line_id
            JOIN enterprise.term term ON term.id=pl.term_id
            WHERE il.invoice_id=:invoice_id LIMIT 1 RETURNING unit_price
        """), {"invoice_id": invoice_id, "order_line": order_line})
        db.execute(text("""
            INSERT INTO enterprise.invoice_line (id, invoice_id, purchase_line_id, quantity, unit_price)
            VALUES (:extra_id, :invoice_id, :order_line, 1, :price)
        """), {"extra_id": extra_id, "invoice_id": invoice_id, "order_line": order_line, "price": price})
        db.execute(text("UPDATE enterprise.invoice SET total=total+:price WHERE id=:invoice_id"),
                   {"invoice_id": invoice_id, "price": price})
    owner.dispose()
    refreshed = assert_json(client.post("/api/v1/analytics/baseline/run", json={}))
    finding = next(f for f in refreshed["findings"] if f"invoice_line:{extra_id}" in f["exposure_ids"])
    assert finding["status"] == "supported_candidate"
    verification = assert_json(client.post("/api/v1/verifications", json={
        "baseline": finding, "fingerprint": refreshed["dataset_fingerprint"],
    }))
    assert verification["opportunity_id"]
    assert set(verification["recalculated"]["exposure_ids"]) == set(finding["exposure_ids"])
