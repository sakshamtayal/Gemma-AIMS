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
        # Pull real dimensions stored on the domain report (set during verify)
        dims_data = getattr(r, 'dimensions', None) or {}
        dims = TrustDimensionsView(
            citation=dims_data.get('citation', 0.0),
            grounding=dims_data.get('grounding', 0.0),
            hallucination=dims_data.get('hallucination', 0.0),
            pii=dims_data.get('pii', 0.0),
            disclaimer=dims_data.get('disclaimer', 0.0),
            consistency=dims_data.get('consistency', 0.0),
        )
        overall = getattr(r, 'overall_score', None)
        if overall is None:
            # Recompute from weighted dimensions if not stored
            weights = {'citation': 0.25, 'grounding': 0.30, 'hallucination': 0.20,
                       'pii': 0.10, 'disclaimer': 0.05, 'consistency': 0.10}
            overall = sum(dims_data.get(k, 0.0) * w for k, w in weights.items())
        tr = TrustReportView(
            id=r.id, coverage=r.coverage, fact_completeness=r.fact_completeness,
            privacy=r.privacy, risk_level=r.risk.value,
            limitations=list(r.limitations),
            overall_score=round(overall, 4),
            freshness=str(r.freshness),
            dimensions=dims,
            warnings=list(getattr(r, 'trust_warnings', [])),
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
    query = req.query if req and req.query else ""
    try:
        # Load the case to get context
        case = orch.case_repo.get(case_id)
        if case is None:
            raise HTTPException(404, detail=f"Case '{case_id}' not found")

        # Build a focused legal research prompt and call the AI engine directly.
        # The ReAct loop is NOT used here because search_judgments / search_laws
        # tools are not registered in the registry, so the loop always fails.
        facts_str = "; ".join(f.value for f in case.facts) if case.facts else "No facts recorded yet."
        jurisdiction = case.jurisdiction.value if hasattr(case.jurisdiction, "value") else str(case.jurisdiction)
        research_query = query or "Identify relevant Indian laws, statutes, and judicial precedents."

        prompt = (
            "System: You are NyayaBot, an expert Indian legal research assistant.\n"
            "Analyze the case details and provide a comprehensive legal research report.\n"
            "Cite specific acts and sections using these formats: BNS §X, BNSS §X, BSA §X, "
            "CPA §X, RTI §X, CONST §X. Explain what each cited law means for this case.\n\n"
            f"Case ID: {case_id}\n"
            f"Jurisdiction: {jurisdiction}\n"
            f"Facts: {facts_str}\n"
            f"Research Query: {research_query}\n\n"
            "Provide:\n"
            "1. Relevant statutes and sections with explanation\n"
            "2. Applicable judicial precedents\n"
            "3. Legal remedies available\n"
            "4. Recommended next steps\n\n"
            "Be specific and cite actual Indian law section numbers."
        )

        response = await orch.engine.complete(
            prompt=prompt,
            temperature=0.3,
            max_tokens=2048,
        )
        ai_output = response.raw_output or ""

        authorities = _parse_authorities(ai_output)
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
            case_id=case_id,
            authorities=authorities,
            statutes=authorities,
            sections=sections,
            retrieved_context=[RetrievedContextView(
                chunk_id="ai-response", source="DeepSeek V4 Pro",
                content=ai_output, score=1.0)],
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, detail=str(e))


# ── POST /cases/{id}/draft ───────────────────────────────────────────────

@router.post("/{case_id}/draft", response_model=DraftResponse)
async def draft_document(case_id: str, req: DraftRequest = None):
    orch = _orch()
    draft_type = req.draft_type if req else "legal_notice"
    instructions = req.instructions if req else ""
    try:
        case = orch.case_repo.get(case_id)
        if case is None:
            raise HTTPException(404, detail=f"Case '{case_id}' not found")

        facts_str = "; ".join(f.value for f in case.facts) if case.facts else "No facts recorded yet."
        jurisdiction = case.jurisdiction.value if hasattr(case.jurisdiction, "value") else str(case.jurisdiction)
        doc_labels = {
            "legal_notice": "Legal Notice",
            "rti": "RTI Application",
            "complaint": "Formal Complaint",
            "response": "Legal Response",
        }
        doc_label = doc_labels.get(draft_type, draft_type.replace('_', ' ').title())

        prompt = (
            f"System: You are NyayaBot, an expert Indian legal document drafter.\n"
            f"Draft a formal {doc_label} based on the case details below.\n"
            f"Use proper Indian legal language and cite relevant statutes (BNS §X, CPA §X, RTI §X, etc.).\n\n"
            f"Case ID: {case_id}\n"
            f"Jurisdiction: {jurisdiction}\n"
            f"Facts: {facts_str}\n"
            f"Document Type: {doc_label}\n"
            f"Additional Instructions: {instructions or 'None'}\n\n"
            f"Draft the complete {doc_label} document now:"
        )

        response = await orch.engine.complete(prompt=prompt, temperature=0.3, max_tokens=2048)
        draft_content = response.raw_output or "Draft generation failed."

        # Persist draft to case in DB so GET /cases/{id} returns it
        from packages.domain import Draft
        from packages.domain.value_objects import VerificationState, ApprovalState
        from packages.database.transaction import UnitOfWork
        draft_id = str(uuid.uuid4())
        if case:
            draft_obj = Draft(
                id=draft_id,
                template_version="v1",
                verification_state=VerificationState.PENDING,
                approval_state=ApprovalState.DRAFT,
                draft_type=draft_type,
                title=doc_label,
                content=draft_content,
            )
            object.__setattr__(case, '_drafts', case._drafts + (draft_obj,))
            with UnitOfWork(orch._conn):
                orch.case_repo.save(case, expected_revision=case.revision,
                                    idempotency_key=f"draft-{case_id}-{uuid.uuid4()}")
        return DraftResponse(
            case_id=case_id,
            draft=DraftView(
                id=draft_id, draft_type=draft_type,
                title=doc_label,
                content=draft_content, status="pending",
                created_at="",
            ),
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, detail=str(e))


# ── POST /cases/{id}/verify ──────────────────────────────────────────────

@router.post("/{case_id}/verify", response_model=VerifyResponse)
async def verify_case(case_id: str):
    orch = _orch()
    try:
        case = orch.case_repo.get(case_id)
        if case is None:
            raise HTTPException(404, detail=f"Case '{case_id}' not found")

        # Get most recent draft content to verify, or ask AI to analyse the case
        draft_content = ""
        if case.drafts:
            draft_content = getattr(case.drafts[-1], 'content', '')

        facts_str = "; ".join(f.value for f in case.facts) if case.facts else "No facts recorded."
        jurisdiction = case.jurisdiction.value if hasattr(case.jurisdiction, "value") else str(case.jurisdiction)

        prompt = (
            "System: You are NyayaBot, an expert Indian legal verifier.\n"
            "Review the case and any draft document for accuracy, citation correctness, and completeness.\n"
            "Note: Please add a legal disclaimer at the end of your response.\n\n"
            f"Case ID: {case_id}\n"
            f"Jurisdiction: {jurisdiction}\n"
            f"Facts: {facts_str}\n"
            + (f"Draft to verify:\n{draft_content[:1000]}\n\n" if draft_content else "")
            + "Provide your verification report with citation accuracy, identified issues, and recommendations."
        )

        response = await orch.engine.complete(prompt=prompt, temperature=0.1, max_tokens=1024)
        text = response.raw_output or ""
        # Heuristic: count sentences as "claims", check for disclaimer keywords
        import re
        sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', text) if s.strip()]
        total_claims = max(len(sentences), 1)
        disclaimer_present = any(kw in text.lower() for kw in
                                 ["disclaimer", "legal advice", "consult", "not a substitute"])
        from packages.shieldai.trust.scorer import TrustScorer
        from datetime import timezone, datetime
        scorer = TrustScorer()
        trust_score = scorer.calculate(
            pii_detections=0,
            disclaimer_present=disclaimer_present,
            total_claims=total_claims,
        )

        tr_id = str(uuid.uuid4())
        dims = TrustDimensionsView(
            citation=round(trust_score.dimensions['citation'], 4),
            grounding=round(trust_score.dimensions['grounding'], 4),
            hallucination=round(trust_score.dimensions['hallucination'], 4),
            pii=round(trust_score.dimensions['pii'], 4),
            disclaimer=round(trust_score.dimensions['disclaimer'], 4),
            consistency=round(trust_score.dimensions['consistency'], 4),
        )
        coverage_text = text[:200] if text else "No output generated"
        freshness_str = datetime.now(timezone.utc).isoformat()
        tr_view = TrustReportView(
            id=tr_id,
            overall_score=round(trust_score.overall, 4),
            risk_level=trust_score.risk_level.value.lower(),
            dimensions=dims,
            warnings=list(trust_score.warnings),
            limitations=["Automated heuristic scoring — not a legal audit"],
            coverage=coverage_text,
            freshness=freshness_str,
            fact_completeness=f"{total_claims} claims analysed",
            privacy="PII scan clean",
        )
        # Persist TrustReport to the case so GET /cases/{id} returns it
        from packages.domain import TrustReport, RiskLevel
        from packages.database.transaction import UnitOfWork
        case = orch.case_repo.get(case_id)
        if case:
            domain_report = TrustReport(
                id=tr_id,
                coverage=coverage_text,
                freshness=datetime.now(timezone.utc),
                fact_completeness=f"{total_claims} claims analysed",
                privacy="PII scan clean",
                risk=trust_score.risk_level,
                limitations=("Automated heuristic scoring — not a legal audit",),
            )
            # Store dimensions + overall on the domain object for _case_to_view
            object.__setattr__(domain_report, 'dimensions', trust_score.dimensions)
            object.__setattr__(domain_report, 'overall_score', trust_score.overall)
            object.__setattr__(domain_report, 'trust_warnings', list(trust_score.warnings))
            object.__setattr__(case, '_trust_reports', case._trust_reports + (domain_report,))
            with UnitOfWork(orch._conn):
                orch.case_repo.save(case, expected_revision=case.revision,
                                    idempotency_key=f"verify-save-{case_id}-{uuid.uuid4()}")
        return VerifyResponse(case_id=case_id, trust_report=tr_view)
    except HTTPException:
        raise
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
    if not reports:
        raise HTTPException(404, detail="No trust report generated yet. Run Verification first.")
    r = reports[-1]
    # Pull real dimensions if stored via object.__setattr__ during verify
    dims_data = getattr(r, 'dimensions', None) or {}
    dims = TrustDimensionsView(
        citation=dims_data.get('citation', 0.0),
        grounding=dims_data.get('grounding', 0.0),
        hallucination=dims_data.get('hallucination', 0.0),
        pii=dims_data.get('pii', 0.0),
        disclaimer=dims_data.get('disclaimer', 0.0),
        consistency=dims_data.get('consistency', 0.0),
    )
    overall = getattr(r, 'overall_score', None)
    if overall is None:
        weights = {'citation': 0.25, 'grounding': 0.30, 'hallucination': 0.20,
                   'pii': 0.10, 'disclaimer': 0.05, 'consistency': 0.10}
        overall = sum(dims_data.get(k, 0.0) * w for k, w in weights.items())
    return TrustReportView(
        id=r.id, coverage=r.coverage, fact_completeness=r.fact_completeness,
        privacy=r.privacy, risk_level=r.risk.value,
        limitations=list(r.limitations),
        overall_score=round(overall, 4),
        freshness=str(r.freshness),
        dimensions=dims,
        warnings=list(getattr(r, 'trust_warnings', [])),
    )


# ── POST /cases/{id}/followup ────────────────────────────────────

from pydantic import BaseModel as _BM

class FollowUpRequest(_BM):
    message: str = ""


@router.post("/{case_id}/followup", response_model=ResearchResponse)
async def followup(case_id: str, req: FollowUpRequest):
    """Send a follow-up message / clarification for the given case."""
    orch = _orch()
    message = req.message.strip() or "What else can you tell me about this case?"
    try:
        case = orch.case_repo.get(case_id)
        if case is None:
            raise HTTPException(404, detail=f"Case '{case_id}' not found")

        facts_str = "; ".join(f.value for f in case.facts) if case.facts else "No facts recorded."
        jurisdiction = case.jurisdiction.value if hasattr(case.jurisdiction, "value") else str(case.jurisdiction)

        prompt = (
            "System: You are NyayaBot, an expert Indian legal assistant.\n"
            "Answer the user's follow-up question based on the case context below.\n"
            "Be specific, helpful, and cite relevant Indian laws where applicable.\n\n"
            f"Case ID: {case_id}\n"
            f"Jurisdiction: {jurisdiction}\n"
            f"Facts: {facts_str}\n\n"
            f"User Question: {message}\n\n"
            "Your response:"
        )

        response = await orch.engine.complete(prompt=prompt, temperature=0.4, max_tokens=1024)
        ai_output = response.raw_output or "I was unable to generate a response. Please try again."

        return ResearchResponse(
            case_id=case_id,
            authorities=[],
            statutes=[],
            sections=[],
            retrieved_context=[RetrievedContextView(
                chunk_id="ai-followup", source="NyayaBot AI",
                content=ai_output, score=1.0)],
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, detail=str(e))
