"""Case endpoints — all routed through Workflow, zero domain imports."""

import uuid
from typing import List
from fastapi import APIRouter, HTTPException
from packages.api.schemas import (
    CreateCaseRequest, CaseView,
    ResearchRequest, ResearchResponse,
    DraftRequest, DraftResponse,
    VerifyResponse, TrustReportView,
)
from packages.workflow import Orchestrator, Actor, ActorRole

router = APIRouter(prefix="/cases", tags=["cases"])


def _orch() -> Orchestrator:
    from packages.api.main import get_orchestrator as go
    o = go()
    if o is None:
        raise HTTPException(503, detail="Orchestrator not initialized")
    return o


def _actor() -> Actor:
    return Actor(actor_id="api-user", role=ActorRole.OWNER)


@router.post("", status_code=201, response_model=CaseView)
async def create_case(req: CreateCaseRequest):
    orch = _orch()
    case_id = str(uuid.uuid4())
    user_input = f"{req.title}: {req.description}"

    # Persist case to DB before orchestrator touches it
    from packages.domain import Case
    from packages.domain.value_objects import Jurisdiction, RetentionState
    from packages.domain.lifecycle import CaseState
    from packages.database.transaction import UnitOfWork
    try:
        j = Jurisdiction(req.jurisdiction) if req.jurisdiction in {j.value for j in Jurisdiction} else Jurisdiction.IN
    except Exception:
        j = Jurisdiction.IN
    case = Case(id=case_id, owner="api-user", jurisdiction=j,
                language="en", retention_state=RetentionState.STANDARD_3YR)
    with UnitOfWork(orch._conn):
        orch.case_repo.save(case, expected_revision=0, idempotency_key=f"create-{case_id}-init")

    try:
        result = await orch.process(
            case_id=case_id, user_input=user_input, actor=_actor(),
            correlation_id=f"create-{case_id}",
            idempotency_key=f"create-{case_id}",
        )
        return CaseView(id=result.case_id, title=req.title,
                        case_id=result.case_id, status=result.status,
                        steps_taken=result.steps_taken,
                        final_output=result.final_output, errors=result.errors)
    except Exception as e:
        raise HTTPException(500, detail=str(e))


@router.get("", response_model=List[CaseView])
async def list_cases():
    """Return all non-deleted cases.  Hackathon MVP: returns empty list if
    the orchestrator's case_repo doesn't support listing."""
    orch = _orch()
    if orch is None:
        raise HTTPException(503, detail="Orchestrator not initialized")
    try:
        cases = orch.case_repo.list_by_owner("api-user")
        return [
            CaseView(case_id=c.id, status=c.state.value,
                     steps_taken=c.revision, final_output="", errors=[])
            for c in cases
        ]
    except Exception:
        return []


@router.get("/{case_id}", response_model=CaseView)
async def get_case(case_id: str):
    orch = _orch()
    case = orch.case_repo.get(case_id)
    if case is None:
        raise HTTPException(404, detail=f"Case '{case_id}' not found")
    return CaseView(id=case.id, title=case.id[:8], case_id=case.id,
                    status=case.state.value, steps_taken=case.revision,
                    final_output="", errors=[])


@router.post("/{case_id}/research", response_model=ResearchResponse)
async def research_case(case_id: str, req: ResearchRequest):
    orch = _orch()
    try:
        result = await orch.process(
            case_id=case_id, user_input=req.query, actor=_actor(),
            correlation_id=f"research-{case_id}",
            idempotency_key=f"research-{case_id}",
        )
        return ResearchResponse(
            case_id=result.case_id, status=result.status,
            authorities=[a.tool_name for a in result.history if a.tool_name == "search_laws"],
            errors=result.errors,
        )
    except Exception as e:
        raise HTTPException(500, detail=str(e))


@router.post("/{case_id}/draft", response_model=DraftResponse)
async def draft_document(case_id: str, req: DraftRequest):
    orch = _orch()
    try:
        result = await orch.process(
            case_id=case_id, actor=_actor(),
            user_input=f"Draft {req.draft_type}: {req.instructions}",
            correlation_id=f"draft-{case_id}",
            idempotency_key=f"draft-{case_id}",
        )
        return DraftResponse(case_id=result.case_id, status=result.status,
                             draft_content=result.final_output,
                             errors=result.errors)
    except Exception as e:
        raise HTTPException(500, detail=str(e))


@router.post("/{case_id}/verify", response_model=VerifyResponse)
async def verify_case(case_id: str):
    orch = _orch()
    try:
        result = await orch.process(
            case_id=case_id, actor=_actor(),
            user_input="Verify all citations and generate trust report",
            correlation_id=f"verify-{case_id}",
            idempotency_key=f"verify-{case_id}",
        )
        return VerifyResponse(case_id=result.case_id, status=result.status,
                              errors=result.errors)
    except Exception as e:
        raise HTTPException(500, detail=str(e))


@router.get("/{case_id}/trust-report", response_model=TrustReportView)
async def get_trust_report(case_id: str):
    orch = _orch()
    case = orch.case_repo.get(case_id)
    if case is None:
        raise HTTPException(404, detail=f"Case '{case_id}' not found")
    reports = case.trust_reports
    if not reports:
        raise HTTPException(404, detail=f"No trust report for case '{case_id}'")
    r = reports[-1]
    return TrustReportView(case_id=case_id, coverage=r.coverage,
                           fact_completeness=r.fact_completeness,
                           privacy=r.privacy, risk_level=r.risk.value,
                           limitations=list(r.limitations))
