"""API request/response schemas — matching UI contract."""

from typing import Optional, List, Dict
from pydantic import BaseModel, Field


# ── Requests ───────────────────────────────────────────────────────────────

class CreateCaseRequest(BaseModel):
    title: str = Field(..., min_length=1, description="Case title")
    description: str = Field(..., min_length=1, description="Legal problem description")
    jurisdiction: str = Field(default="IN", description="Jurisdiction code")


class ResearchRequest(BaseModel):
    query: str = Field(default="", description="Legal research query")


class DraftRequest(BaseModel):
    draft_type: str = Field(default="legal_notice", description="Type of document to draft")
    instructions: str = Field(default="", description="Additional drafting instructions")


# ── Nested objects (matching UI types.ts) ──────────────────────────────────

class CitationView(BaseModel):
    id: str = ""
    statute: str = ""
    section: str = ""
    text: str = ""
    jurisdiction: str = ""
    effective_date: Optional[str] = None
    verified: bool = False
    integrity_ok: bool = False


class RetrievedSectionView(BaseModel):
    chunk_id: str = ""
    source_collection: str = ""
    title: str = ""
    content: str = ""
    hierarchy: str = ""
    cross_references: List[str] = []


class RetrievedContextView(BaseModel):
    chunk_id: str = ""
    source: str = ""
    content: str = ""
    score: float = 0.0


class DraftView(BaseModel):
    id: str = ""
    draft_type: str = ""
    title: str = ""
    content: str = ""
    status: str = "pending"
    created_at: str = ""


class TrustDimensionsView(BaseModel):
    citation: float = 0.0
    grounding: float = 0.0
    hallucination: float = 0.0
    pii: float = 0.0
    disclaimer: float = 0.0
    consistency: float = 0.0


class TrustReportView(BaseModel):
    id: str = ""
    overall_score: float = 0.0
    risk_level: str = "routine"
    dimensions: TrustDimensionsView = TrustDimensionsView()
    warnings: List[str] = []
    limitations: List[str] = []
    coverage: str = ""
    freshness: str = ""
    fact_completeness: str = ""
    privacy: str = ""


class WorkflowStatusView(BaseModel):
    current_state: str = ""
    steps_taken: int = 0
    max_steps: int = 15
    last_action: str = ""
    status: str = "running"


class FactView(BaseModel):
    id: str = ""
    value: str = ""
    status: str = "pending"
    source: str = ""
    created_at: str = ""


class EvidenceView(BaseModel):
    id: str = ""
    type: str = "document"
    description: str = ""
    citation_id: Optional[str] = None
    added_at: str = ""


class TimelineEventView(BaseModel):
    id: str = ""
    event_date: str = ""
    description: str = ""
    event_type: str = "other"


# ── Responses ──────────────────────────────────────────────────────────────

class CaseView(BaseModel):
    id: str = ""
    title: str = ""
    description: str = ""
    jurisdiction: str = ""
    state: str = ""
    created_at: str = ""
    updated_at: str = ""
    facts: List[FactView] = []
    evidence: List[EvidenceView] = []
    timeline: List[TimelineEventView] = []
    drafts: List[DraftView] = []
    trust_report: Optional[TrustReportView] = None
    workflow_status: Optional[WorkflowStatusView] = None


class ResearchResponse(BaseModel):
    case_id: str = ""
    authorities: List[CitationView] = []
    statutes: List[CitationView] = []
    sections: List[RetrievedSectionView] = []
    retrieved_context: List[RetrievedContextView] = []


class DraftResponse(BaseModel):
    case_id: str = ""
    draft: DraftView = DraftView()


class VerifyResponse(BaseModel):
    case_id: str = ""
    trust_report: TrustReportView = TrustReportView()


class HealthResponse(BaseModel):
    status: str = "healthy"
    version: str = "1.0.0"
    packages: Dict[str, str] = {}


class ErrorResponse(BaseModel):
    error: str
    detail: str = ""
