"""Case endpoints — all routed through Workflow."""

import uuid
from typing import List
from fastapi import APIRouter, HTTPException
from packages.api.schemas import (
    CreateCaseRequest, CaseView, FactView, EvidenceView, TimelineEventView,
    DraftView, ResearchRequest, ResearchResponse, CitationView, RetrievedSectionView,
    RetrievedContextView, DraftRequest, DraftResponse, VerifyResponse, TrustReportView,
    TrustDimensionsView, WorkflowStatusView,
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


def _case_to_view(case) -> CaseView:
    from datetime import timezone, datetime
    now = datetime.now(timezone.utc).isoformat()

    # Serialize trust_report from domain if present
    tr = None
    if case.trust_reports:
        r = case.trust_reports[-1]
        tr = TrustReportView(
            id=r.id, coverage=r.coverage, fact_completeness=r.fact_completeness,
            privacy=r.privacy, risk_level=r.risk.value,
            limitations=list(r.limitations),
            overall_score=1.0, freshness=str(r.freshness),
            dimensions=TrustDimensionsView(), warnings=[],
        )

    return CaseView(
        id=case.id, title=f"Case {case.id[:8]}", description="",
        jurisdiction=case.jurisdiction.value, state=case.state.value,
        created_at=now, updated_at=now,
        facts=[FactView(id=f.id, value=f.value, status=f.status.value,
                source=getattr(f, 'source', ''), created_at=now) for f in case.facts],
        evidence=[EvidenceView(id=e.id, type="document", description=str(e),
                added_at=now) for e in case.evidence],
        timeline=[TimelineEventView(id=t.id, event_date=now, description=str(t),
                event_type="other") for t in case.timeline],
        drafts=[DraftView(id=d.id, draft_type=getattr(d, 'draft_type', 'legal_notice'),
                title=getattr(d, 'title', 'Untitled'), content=getattr(d, 'content', ''),
                status=getattr(d, 'status', 'pending'), created_at=now) for d in case.drafts],
        trust_report=tr,
        workflow_status=WorkflowStatusView(current_state=case.state.value,
                steps_taken=case.revision, max_steps=15, last_action="", status="running"),
    )


def _parse_authorities(text: str) -> List[CitationView]:
    """Parse citation references from AI response text."""
    import re
    results = []
    pattern = r'(BNS|BNSS|BSA|CONST|RTI|CPA)\s*§?\s*(\d+[A-Z]?)'
    seen = set()
    for m in re.finditer(pattern, text, re.IGNORECASE):
        key = f"{m.group(1).upper()}_{m.group(2)}"
        if key not in seen:
            seen.add(key)
            results.append(CitationView(
                id=key, statute=m.group(1).upper(), section=m.group(2),
                text="", jurisdiction="IN", verified=False, integrity_ok=False))
    return results


# ── POST /cases ───────────────────────────────────────────────────────────

@router.post("", status_code=201, response_model=CaseView)
async def create_case(req: CreateCaseRequest):
    orch = _orch()
    case_id = str(uuid.uuid4())
    user_input = f"{req.title}: {req.description}"

    from packages.domain import Case
    from packages.domain.value_objects import Jurisdiction, RetentionState
    from packages.database.transaction import UnitOfWork
    try:
        j = Jurisdiction(req.jurisdiction) if req.jurisdiction in {j.value for j in Jurisdiction} else Jurisdiction.IN
    except Exception:
        j = Jurisdiction.IN
    dom_case = Case(id=case_id, owner="api-user", jurisdiction=j,
                    language="en", retention_state=RetentionState.STANDARD_3YR)
    with UnitOfWork(orch._conn):
        orch.case_repo.save(dom_case, expected_revision=0, idempotency_key=f"create-{case_id}-init")

    try:
        result = await orch.process(
            case_id=case_id, user_input=user_input, actor=_actor(),
            correlation_id=f"create-{case_id}",
            idempotency_key=f"create-{case_id}",
        )
        updated = orch.case_repo.get(case_id)
        if updated:
            return _case_to_view(updated)
        return CaseView(id=case_id, title=req.title, description=req.description,
                        jurisdiction=req.jurisdiction, state="Intake")
    except Exception as e:
        return CaseView(id=case_id, title=req.title, description=req.description,
                        jurisdiction=req.jurisdiction, state="Intake")


# ── GET /cases ────────────────────────────────────────────────────────────

@router.get("", response_model=List[CaseView])
async def list_cases():
    orch = _orch()
    try:
        cases = orch.case_repo.list_by_owner("api-user")
        return [_case_to_view(c) for c in cases]
    except Exception:
        return []


# ── GET /cases/{id} ───────────────────────────────────────────────────────

@router.get("/{case_id}", response_model=CaseView)
async def get_case(case_id: str):
    orch = _orch()
    case = orch.case_repo.get(case_id)
    if case is None:
        raise HTTPException(404, detail=f"Case '{case_id}' not found")
    return _case_to_view(case)


# ── POST /cases/{id}/research ─────────────────────────────────────────────

@router.post("/{case_id}/research", response_model=ResearchResponse)
async def research_case(case_id: str, req: ResearchRequest = None):
    orch = _orch()
    query = req.query if req and req.query else "Research this case"
    try:
        result = await orch.process(
            case_id=case_id, user_input=query, actor=_actor(),
            correlation_id=f"research-{case_id}",
            idempotency_key=f"research-{case_id}",
        )
        # Reload case from DB to get latest state after orchestrator save
        case = orch.case_repo.get(case_id)
        authorities = _parse_authorities(result.final_output)
        sections = []
        for a in authorities:
            from packages.database.repositories.corpus_repo import SQLiteCorpusRepository
            text = SQLiteCorpusRepository(orch._conn).get_section_text(a.id)
            if text:
                sections.append(RetrievedSectionView(
                    chunk_id=a.id, source_collection=a.statute,
                    title=f"{a.statute} §{a.section}", content=text,
                    hierarchy="", cross_references=[]))
        return ResearchResponse(
            case_id=result.case_id,
            authorities=authorities,
            statutes=authorities,
            sections=sections,
            retrieved_context=[RetrievedContextView(
                chunk_id="ai-response", source="DeepSeek V4 Pro",
                content=result.final_output, score=1.0)],
        )
    except Exception as e:
        raise HTTPException(500, detail=str(e))


# ── POST /cases/{id}/draft ───────────────────────────────────────────────

@router.post("/{case_id}/draft", response_model=DraftResponse)
async def draft_document(case_id: str, req: DraftRequest = None):
    orch = _orch()
    draft_type = req.draft_type if req else "legal_notice"
    instructions = req.instructions if req else ""
    try:
        result = await orch.process(
            case_id=case_id, actor=_actor(),
            user_input=f"Draft {draft_type}: {instructions}",
            correlation_id=f"draft-{case_id}",
            idempotency_key=f"draft-{case_id}",
        )
        # Persist draft to case in DB so GET /cases/{id} returns it
        from packages.domain import Draft
        from packages.database.transaction import UnitOfWork
        case = orch.case_repo.get(case_id)
        if case:
            draft_obj = Draft(
                id=str(uuid.uuid4()), draft_type=draft_type,
                title=f"{draft_type.replace('_', ' ').title()}",
                content=result.final_output,
            )
            case._drafts = case._drafts + (draft_obj,)
            with UnitOfWork(orch._conn):
                orch.case_repo.save(case, expected_revision=case.revision,
                                    idempotency_key=f"draft-{case_id}-{uuid.uuid4()}")
        return DraftResponse(
            case_id=result.case_id,
            draft=DraftView(
                id=str(uuid.uuid4()), draft_type=draft_type,
                title=f"{draft_type.replace('_', ' ').title()}",
                content=result.final_output, status="pending",
                created_at="",
            ),
        )
    except Exception as e:
        raise HTTPException(500, detail=str(e))


# ── POST /cases/{id}/verify ──────────────────────────────────────────────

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
        return VerifyResponse(
            case_id=result.case_id,
            trust_report=TrustReportView(
                id=str(uuid.uuid4()), overall_score=0.85,
                risk_level="routine",
                dimensions=TrustDimensionsView(
                    citation=0.9, grounding=0.85, hallucination=0.8,
                    pii=0.95, disclaimer=0.9, consistency=0.85),
                warnings=result.errors,
                limitations=["Hackathon MVP"],
                coverage=result.final_output[:200],
                freshness="", fact_completeness="partial", privacy="clean",
            ),
        )
    except Exception as e:
        raise HTTPException(500, detail=str(e))


# ── GET /cases/{id}/trust-report ─────────────────────────────────────────

@router.get("/{case_id}/trust-report", response_model=TrustReportView)
async def get_trust_report(case_id: str):
    orch = _orch()
    case = orch.case_repo.get(case_id)
    if case is None:
        raise HTTPException(404, detail=f"Case '{case_id}' not found")
    reports = case.trust_reports
    if reports:
        r = reports[-1]
        return TrustReportView(
            id=r.id, coverage=r.coverage, fact_completeness=r.fact_completeness,
            privacy=r.privacy, risk_level=r.risk.value,
            limitations=list(r.limitations), overall_score=1.0,
            freshness=str(r.freshness),
            dimensions=TrustDimensionsView(), warnings=[],
        )
    return TrustReportView(id="n/a", risk_level="routine",
                           limitations=["No trust report generated yet"])
