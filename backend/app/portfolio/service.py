import hashlib
import json
from decimal import Decimal
from time import perf_counter
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import func, insert, select, text, update

from app.analytics.baseline import configure_read_only, dataset_metadata
from app.analytics.contracts import Classification, Period, Scope, Status
from app.analytics.finance import (PaymentPrevention, PromotionImprovement, model_conditional_opportunity,
                                   model_opportunity)
from app.investigations.store import Store

from .contracts import Opportunity, Portfolio, Verification
from .schema_v1 import approval, opportunity, proposal, simulation, verification
from .verify import amounts, evidence_ids, judge, reconstruct, valid_references

OWNERS = {"expense":"Accounts payable","procurement":"Procurement","margin":"Commercial operations"}
APPROVED = {"verified","verified_with_limitations"}
TRANSITIONS = {
    ("draft","submit"):"pending_approval", ("pending_approval","approve"):"approved",
    ("pending_approval","reject"):"rejected", ("pending_approval","request_changes"):"changes_requested",
    ("draft","cancel"):"cancelled", ("pending_approval","cancel"):"cancelled",
    ("approved","cancel"):"cancelled", ("changes_requested","cancel"):"cancelled",
}


def digest(*parts):
    return hashlib.sha256(json.dumps(parts, sort_keys=True, separators=(",",":")).encode()).hexdigest()


def unpack(row, model=None):
    body = {**row["data"], **{key:value for key,value in row.items() if key!="data"}}
    if model is None:
        return body
    return model.model_validate({key:value for key,value in body.items() if key in model.model_fields})


def require(db, table, identifier, lock=False):
    q = select(table).where(table.c.id==identifier)
    row = db.execute(q.with_for_update() if lock else q).mappings().one_or_none()
    if row is None:
        raise HTTPException(404)
    return row


def load_source(engine, request):
    if request.baseline:
        return request.baseline, request.fingerprint, Scope(), request.baseline_period
    store = Store(engine)
    run = store.get(request.investigation_id)
    if not run or not run.report:
        raise HTTPException(404)
    candidate = next((f for f in run.report.findings if f.finding_id==request.candidate_id),None)
    if not candidate:
        raise HTTPException(404)
    cutoff = run.context.period
    for identifier in run.report.finding_sources.get(candidate.finding_id,[]):
        tool = store.tool(run.id, UUID(identifier))
        if tool and tool.arguments.get("period"):
            cutoff = Period.model_validate(tool.arguments["period"])
            break
    return candidate, run.context.fingerprint, run.context.scope, cutoff


def priority(finding):
    if any(e.classification == Classification.OUTSTANDING and e.amount > 0 for e in finding.exposure):
        return 1
    return 2 if any(e.classification == Classification.LOSS for e in finding.exposure) else 3


def exposure_relation(old, data):
    shared = set(old["exposure_ids"]) & set(data["exposure_ids"])
    if not shared:
        return None
    return "conflicting_classification_or_amount" if old["exposure_ids"] == data["exposure_ids"] else "partial_overlap"


def reconcile(db, fingerprint, fresh, outcome):
    keys = sorted(set(fresh.exposure_ids))
    classified = {k:str(v) for k,v in amounts(fresh).items()}
    identifier = digest(fingerprint, keys, classified)
    existing = db.execute(select(opportunity).where(opportunity.c.id==identifier)).mappings().one_or_none()
    if existing:
        return identifier
    data = {
        "title": fresh.subtype.replace("_"," ").capitalize(), "owner":OWNERS[fresh.category],
        "entity_ids":[str(value) for value in fresh.entity_ids], "exposure_ids":keys,
        "exposures":[value.model_dump(mode="json") for value in fresh.exposure],
        "relationships":[], "verification_outcome":outcome,
        "assumptions":[a.description for a in fresh.assumptions],
    }
    matches = db.execute(select(opportunity).where(opportunity.c.fingerprint==fingerprint,
        opportunity.c.data["exposure_ids"].has_any(cast_keys(keys)))).mappings().all()
    # Exclude both sides of an unresolved overlap. Evidence is retained for review.
    for related in matches:
        if not exposure_relation(related["data"],data):
            continue
        data["relationships"].append(related["id"])
        body = {**related["data"],"relationships":sorted({*related["data"]["relationships"],identifier})}
        db.execute(update(opportunity).where(opportunity.c.id==related["id"])
                   .values(data=body,state="overlap_review",updated_at=func.now()))
    db.execute(insert(opportunity).values(
        id=identifier,fingerprint=fingerprint,category=fresh.category,priority=priority(fresh),
        state="overlap_review" if data["relationships"] else "eligible",
        largest_amount=max(e.amount for e in fresh.exposure),data=data))
    return identifier


def cast_keys(keys):
    from sqlalchemy import cast
    from sqlalchemy.dialects.postgresql import ARRAY
    from sqlalchemy import String
    return cast(keys, ARRAY(String))


def verify(engine, request):
    timer = perf_counter()
    candidate, fingerprint, scope, period = load_source(engine, request)
    if len(candidate.exposure_ids)>60 or len(evidence_ids(candidate))>64:
        raise HTTPException(422)
    serial = candidate.model_dump(mode="json")
    identity = [fingerprint, str(request.investigation_id), serial]
    with engine.connect() as db:
        db = configure_read_only(db)
        metadata = dataset_metadata(db)
        actual = Period(start=metadata["start_date"],end=metadata["end_date"])
        if request.baseline_period and request.baseline_period != actual:
            identity.append(request.baseline_period.model_dump(mode="json"))
        key = digest(*identity)
        period = period or actual
        fresh = None
        if metadata["fingerprint"] != fingerprint:
            outcome, reason = "superseded", "The source dataset fingerprint is no longer active."
        elif (not actual.start <= period.start <= candidate.period.start < candidate.period.end <= period.end <= actual.end
              or candidate.category not in scope.categories):
            outcome, reason = "rejected", "Candidate scope falls outside the authorized reporting period or category."
        elif candidate.status != Status.SUPPORTED or not candidate.supporting_evidence:
            outcome, reason = "rejected", "Only supported candidates with source citations qualify for verification."
        else:
            refs = evidence_ids(candidate)
            refs_valid = valid_references(db, refs)
            if refs_valid:
                try:
                    fresh = reconstruct(db,candidate,period,scope)
                except (ValueError,KeyError):
                    refs_valid = False
            if fresh is not None:
                refs_valid = refs_valid and refs.issubset(evidence_ids(fresh))
            outcome, reason = judge(candidate,fresh,refs_valid)
    original, revised = amounts(candidate), amounts(fresh)
    data = {
        "original":serial, "recalculated":fresh.model_dump(mode="json") if fresh else None,
        "discrepancies":{label:str(revised.get(label,Decimal(0))-original.get(label,Decimal(0)))
                         for label in sorted(set(original)|set(revised))},
        "reason":reason,"method":"Independent scoped PostgreSQL reconstruction with shared deterministic arithmetic",
        "limitations":list(fresh.unresolved_questions) if fresh else [],
        "elapsed_ms":round((perf_counter()-timer)*1000,2),
    }
    with engine.begin() as db:
        db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:fingerprint,0))"),{"fingerprint":fingerprint})
        duplicate = db.execute(select(verification).where(verification.c.request_key==key)).mappings().one_or_none()
        if duplicate:
            return unpack(duplicate,Verification)
        latest = dataset_metadata(db)
        if latest["fingerprint"]!=fingerprint:
            outcome = "superseded"
            data["reason"] = "The source dataset fingerprint is no longer active."
        identifier = None
        if outcome in APPROVED:
            reconciliation_start = perf_counter()
            identifier = reconcile(db,fingerprint,fresh,outcome)
            data["reconciliation_ms"] = round((perf_counter()-reconciliation_start)*1000,2)
        row = db.execute(insert(verification).values(id=uuid4(),request_key=key,
            investigation_id=request.investigation_id,candidate_id=candidate.finding_id,
            fingerprint=fingerprint,opportunity_id=identifier,outcome=outcome,data=data)
            .returning(verification)).mappings().one()
        return unpack(row,Verification)


def portfolio(db, offset, limit, category=None, state=None, classification=None, owner=None,
              outcome=None, sort="priority", priority_filter=None, minimum=None):
    fingerprint = dataset_metadata(db)["fingerprint"]
    rows = select(opportunity).where(opportunity.c.fingerprint==fingerprint)
    if category:
        rows = rows.where(opportunity.c.category==category)
    if state:
        rows = rows.where(opportunity.c.state==state)
    if priority_filter:
        rows = rows.where(opportunity.c.priority==priority_filter)
    if minimum is not None:
        rows = rows.where(opportunity.c.largest_amount>=minimum)
    if owner:
        rows = rows.where(opportunity.c.data["owner"].astext==owner)
    if outcome:
        rows = rows.where(opportunity.c.data["verification_outcome"].astext==outcome)
    if classification:
        rows = rows.where(opportunity.c.data["exposures"].contains([{"classification":classification}]))
    ordering = (opportunity.c.priority, opportunity.c.largest_amount.desc()) if sort=="priority" else (opportunity.c.largest_amount.desc(),)
    displayed = db.execute(rows.order_by(*ordering,opportunity.c.id).offset(offset).limit(limit)).mappings()
    items = [unpack(row,Opportunity) for row in displayed]
    totals = dict(db.execute(text("""
        SELECT e->>'classification', sum((e->>'amount')::numeric)
        FROM investigation.opportunity o CROSS JOIN LATERAL jsonb_array_elements(o.data->'exposures') e
        WHERE fingerprint=:fingerprint AND state='eligible' GROUP BY e->>'classification'
    """),{"fingerprint":fingerprint}).all())
    counts = dict(db.execute(select(opportunity.c.state,func.count()).where(
        opportunity.c.fingerprint==fingerprint).group_by(opportunity.c.state)).all())
    counters = candidate_counts(db, fingerprint)
    return Portfolio(totals=totals,outcomes=counters,unique_exposures=counts.get("eligible",0),
                     excluded_overlap=counts.get("overlap_review",0),items=items)


def candidate_counts(db, fingerprint):
    # Investigations persist findings in reports. A submitted baseline candidate is persisted in verification.
    rows = db.execute(text("""
        WITH persisted AS (
            SELECT DISTINCT r.id, r.context->>'fingerprint' AS fingerprint, f->>'finding_id' AS candidate_id
            FROM investigation.run r
            CROSS JOIN LATERAL jsonb_array_elements(r.report->'findings') f
            WHERE f->>'status' = 'supported_candidate'
        ), latest AS (
            SELECT DISTINCT ON (investigation_id, fingerprint, candidate_id)
                investigation_id, fingerprint, candidate_id, outcome
            FROM investigation.verification
            ORDER BY investigation_id, fingerprint, candidate_id, created_at DESC, id DESC
        ), statuses AS (
            SELECT CASE WHEN p.fingerprint <> :fingerprint THEN 'superseded'
                        ELSE coalesce(v.outcome, 'pending_verification') END AS status
            FROM persisted p LEFT JOIN latest v
                ON v.investigation_id=p.id AND v.fingerprint=p.fingerprint AND v.candidate_id=p.candidate_id
            UNION ALL
            SELECT CASE WHEN fingerprint <> :fingerprint THEN 'superseded' ELSE outcome END
            FROM latest WHERE investigation_id IS NULL
        )
        SELECT status, count(*) FROM statuses GROUP BY status
    """), {"fingerprint": fingerprint})
    return {**dict.fromkeys(("pending_verification", "verified", "verified_with_limitations",
                             "rejected", "insufficient_evidence", "superseded"), 0), **dict(rows.all())}


def ensure_actionable(db, identifier):
    item = unpack(require(db,opportunity,identifier,lock=True),Opportunity)
    if item.state != "eligible" or item.fingerprint != dataset_metadata(db)["fingerprint"]:
        raise HTTPException(409)
    return item


def scenario_for(item, scenario):
    if isinstance(scenario, PaymentPrevention):
        classification = Classification.OUTSTANDING
    elif isinstance(scenario, PromotionImprovement):
        if not item.exposure_ids or not all(key.startswith("sale:") for key in item.exposure_ids):
            raise HTTPException(422, detail="Promotional improvement requires verified promotion-policy evidence.")
        classification = Classification.POLICY
    else:
        classification = Classification.LOSS

    eligible = sum((entry.amount for entry in item.exposures if entry.classification == classification),
                   Decimal(0))
    if eligible <= 0:
        raise HTTPException(422, detail="No positive verified exposure for this scenario classification.")
    if isinstance(scenario, (PaymentPrevention, PromotionImprovement)):
        return model_conditional_opportunity(eligible, scenario)
    if scenario.future_realization_rate != 0:
        raise HTTPException(422, detail="These historical exposures do not establish recurring benefits.")
    return model_opportunity(eligible, scenario, one_time_obligation=True)


def proposal_data(item, scenario, refs):
    suggestions = {
        "expense":"Review duplicate payment recovery eligibility or reconcile the outstanding service charge.",
        "procurement":"Review disputed invoice pricing, contractual terms and applicable supplier credits.",
        "margin":"Review promotional stacking permissions or variable fulfillment controls with commercial operations.",
    }
    return {
        "simulation_only":True,"owner":item.owner,"action":suggestions[item.category],
        "justification":"Verified source evidence supports review of this exposure.",
        "requirements":["Reconcile transactional evidence and obtain explicit local demonstration approval."],
        "risks":["Recovery eligibility, future behavior and operational cost require additional evidence."],
        "expected_outcome":"A simulated control or reconciliation step.",
        "related_verification_ids":[str(ref) for ref in refs],
        "exposure_ids":item.exposure_ids,
        "scenario":scenario.model_dump(mode="json") if scenario else None,
        "modeled_outcome":scenario_for(item,scenario).model_dump(mode="json") if scenario else None,
        "realized_financial_benefit":None,
        "realized_explanation":"The demo records simulated actions only. No external financial settlement occurred.",
    }


def create_proposal(db, body):
    item = ensure_actionable(db,body.opportunity_id)
    refs = db.scalars(select(verification.c.id).where(
        verification.c.opportunity_id==item.id).order_by(verification.c.created_at.desc()).limit(50)).all()
    data = proposal_data(item,body.scenario,refs)
    return unpack(db.execute(insert(proposal).values(id=uuid4(),opportunity_id=item.id,version=1,state="draft",
                                                    data=data).returning(proposal)).mappings().one())


def record_transition(db, row, target, reason, next_version=None, data=None):
    version = next_version or row["version"]
    updated = db.execute(update(proposal).where(proposal.c.id==row["id"]).values(
        version=version,state=target,data=data or row["data"],updated_at=func.now()).returning(proposal)).mappings().one()
    db.execute(insert(approval).values(id=uuid4(),proposal_id=row["id"],version=version,
        previous_state=row["state"],new_state=target,data={"actor":"Local demonstration user","reason":reason,
        "assumptions":row["data"]["scenario"],"new_assumptions":updated["data"]["scenario"]}))
    return unpack(updated)


def change_state(db, identifier, request):
    row = require(db,proposal,identifier,lock=True)
    target = TRANSITIONS.get((row["state"],request.action))
    if not target or row["version"]!=request.version or request.action=="approve" and not request.confirm:
        raise HTTPException(409)
    if target in {"approved","pending_approval"}:
        ensure_actionable(db,row["opportunity_id"])
    return record_transition(db,row,target,request.reason)


def revise(db, identifier, request):
    row = require(db,proposal,identifier,lock=True)
    if row["version"]!=request.version or row["state"] not in {"draft","changes_requested","approved"}:
        raise HTTPException(409)
    item = ensure_actionable(db,row["opportunity_id"])
    data = proposal_data(item,request.scenario,row["data"]["related_verification_ids"])
    return record_transition(db,row,"draft",request.reason,row["version"]+1,data)


def simulate(db, identifier, request):
    row = require(db,proposal,identifier,lock=True)
    if row["version"]!=request.version:
        raise HTTPException(409)
    existing = db.execute(select(simulation).where(
        simulation.c.proposal_id==identifier,simulation.c.version==request.version)).mappings().one_or_none()
    if existing:
        return unpack(existing)
    if row["state"]!="approved":
        raise HTTPException(409)
    ensure_actionable(db,row["opportunity_id"])
    prior_simulation = db.scalar(select(simulation.c.id).join(
        proposal, simulation.c.proposal_id==proposal.c.id
    ).where(proposal.c.opportunity_id==row["opportunity_id"]).limit(1))
    if prior_simulation:
        raise HTTPException(409)
    data = {
        "status":"simulated","action":row["data"]["action"],"simulation_only":True,
        "expected_operational_effect":"Review step recorded in the local demonstration audit history.",
        "assumptions":row["data"]["scenario"],"simulated_financial_outcome":row["data"]["modeled_outcome"],
        "realized_financial_benefit":None,"realized_explanation":row["data"]["realized_explanation"],
        "limitations":["No enterprise records or external systems were changed."],
    }
    saved = db.execute(insert(simulation).values(id=uuid4(),proposal_id=identifier,version=request.version,data=data)
                       .returning(simulation)).mappings().one()
    record_transition(db,row,"simulated","Explicitly confirmed simulation.")
    return unpack(saved)
