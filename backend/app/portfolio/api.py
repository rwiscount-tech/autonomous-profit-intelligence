from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import select

from app.analytics.baseline import DatasetUnavailable
from app.analytics.contracts import Category, Classification, Money
from app.analytics.finance import OpportunityScenario, OpportunityScenarioResult

from . import service
from .contracts import (Batch, Identity, OpportunityDetail, Outcome, Portfolio, Proposal, ProposalDetail,
                        ProposalInput, RevisionInput, Simulate, Simulation, Transition, Verification,
                        VerificationRequest)
from .schema_v1 import approval, opportunity, proposal, simulation, verification

router = APIRouter(prefix="/api/v1", tags=["Verification and opportunity portfolio"])
Offset = Annotated[int, Query(ge=0,le=10000)]
Limit = Annotated[int, Query(ge=1,le=50)]


def engine(request):
    return request.app.state.database


def without_known_secrets(request, body):
    settings = request.app.state.settings
    contents = body.model_dump_json()
    for credential in (settings.openai_api_key,settings.postgres_password,settings.enterprise_reader_password):
        if credential and credential.get_secret_value() and credential.get_secret_value() in contents:
            raise HTTPException(422)


def run_verification(request, body):
    without_known_secrets(request,body)
    try:
        return service.verify(engine(request),body)
    except DatasetUnavailable:
        raise HTTPException(409) from None


@router.post("/verifications",response_model=Verification)
def verify_one(request:Request, body:VerificationRequest):
    return run_verification(request,body)


@router.post("/verifications/batch",response_model=list[Verification])
def verify_batch(request:Request, body:Batch):
    # Independent transactions let already verified items survive a later request error.
    return [run_verification(request,item) for item in body.candidates]


@router.get("/verifications",response_model=list[Verification])
def list_verifications(request:Request, offset:Offset=0, limit:Limit=20):
    with engine(request).connect() as db:
        return [service.unpack(row,Verification) for row in db.execute(select(verification).order_by(
            verification.c.created_at.desc(),verification.c.id).offset(offset).limit(limit)).mappings()]


@router.get("/verifications/{identifier}",response_model=Verification)
def verification_detail(request:Request, identifier:UUID):
    with engine(request).connect() as db:
        return service.unpack(service.require(db,verification,identifier),Verification)


@router.get("/opportunities",response_model=Portfolio)
def get_portfolio(request:Request, offset:Offset=0, limit:Limit=20, category:Category|None=None,
                  classification:Classification|None=None, state:Literal["eligible","overlap_review"]|None=None,
                  owner:Annotated[str,Query(max_length=40)]|None=None, outcome:Outcome|None=None,
                  sort:Literal["priority","amount"]="priority", priority:Annotated[int,Query(ge=1,le=3)]|None=None,
                  minimum:Money|None=None):
    with engine(request).connect() as db:
        try:
            return service.portfolio(db,offset,limit,category,state,classification,owner,outcome,sort,priority,minimum)
        except DatasetUnavailable:
            return Portfolio(totals={},outcomes={},unique_exposures=0,excluded_overlap=0,items=[])


@router.get("/opportunities/{identifier}",response_model=OpportunityDetail)
def opportunity_detail(request:Request, identifier:Identity, offset:Offset=0, limit:Limit=20):
    with engine(request).connect() as db:
        item=service.unpack(service.require(db,opportunity,identifier),service.Opportunity)
        rows=db.execute(select(verification).where(verification.c.opportunity_id==identifier)
                        .order_by(verification.c.created_at.desc(),verification.c.id).offset(offset).limit(limit)).mappings()
        return OpportunityDetail(opportunity=item,verifications=[service.unpack(r,Verification) for r in rows])


@router.post("/opportunities/{identifier}/scenario",response_model=OpportunityScenarioResult)
def scenario(request:Request, identifier:Identity, body:OpportunityScenario):
    with engine(request).begin() as db:
        return service.scenario_for(service.ensure_actionable(db,identifier),body)


@router.post("/remediations",response_model=Proposal,status_code=201)
def create(request:Request, body:ProposalInput):
    with engine(request).begin() as db:
        return service.create_proposal(db,body)


@router.get("/remediations",response_model=list[Proposal])
def list_proposals(request:Request, offset:Offset=0, limit:Limit=20,
                   state:Annotated[str,Query(max_length=30)]|None=None):
    with engine(request).connect() as db:
        query=select(proposal)
        if state:
            query=query.where(proposal.c.state==state)
        return [service.unpack(row) for row in db.execute(query.order_by(proposal.c.created_at.desc(),proposal.c.id)
                                                         .offset(offset).limit(limit)).mappings()]


@router.get("/remediations/{identifier}",response_model=ProposalDetail)
def proposal_detail(request:Request, identifier:UUID, offset:Offset=0, limit:Limit=20):
    with engine(request).connect() as db:
        row=service.require(db,proposal,identifier)
        def history(table):
            return [service.unpack(entry) for entry in db.execute(select(table).where(table.c.proposal_id==identifier)
                     .order_by(table.c.created_at,table.c.id).offset(offset).limit(limit)).mappings()]
        return {"proposal":service.unpack(row),"history":history(approval),"simulations":history(simulation)}


@router.post("/remediations/{identifier}/transition",response_model=Proposal)
def transition(request:Request, identifier:UUID, body:Transition):
    without_known_secrets(request,body)
    with engine(request).begin() as db:
        return service.change_state(db,identifier,body)


@router.post("/remediations/{identifier}/revise",response_model=Proposal)
def revise(request:Request, identifier:UUID, body:RevisionInput):
    without_known_secrets(request,body)
    with engine(request).begin() as db:
        return service.revise(db,identifier,body)


@router.post("/remediations/{identifier}/simulate",response_model=Simulation)
def simulate(request:Request, identifier:UUID, body:Simulate):
    with engine(request).begin() as db:
        return service.simulate(db,identifier,body)
