"""API request/response schemas — the API contract."""

from typing import Optional, List
from pydantic import BaseModel, Field


class CreateCaseRequest(BaseModel):
    title: str = Field(..., min_length=1, description="Case title")
    description: str = Field(..., min_length=1, description="Legal problem description")
    jurisdiction: str = Field(default="IN", description="Jurisdiction code")


class CaseView(BaseModel):
    id: str = ""
    title: str = ""
    case_id: str = ""
    status: str = ""
    steps_taken: int = 0
    final_output: str = ""
    errors: List[str] = []


class ResearchRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Legal research query")


class ResearchResponse(BaseModel):
    case_id: str
    status: str
    authorities: List[str] = []
    errors: List[str] = []


class DraftRequest(BaseModel):
    draft_type: str = Field(..., description="Type of document to draft")
    instructions: str = Field("", description="Additional drafting instructions")


class DraftResponse(BaseModel):
    case_id: str
    status: str
    draft_content: str = ""
    errors: List[str] = []


class VerifyResponse(BaseModel):
    case_id: str
    status: str
    trust_score: Optional[float] = None
    risk_level: str = "routine"
    warnings: List[str] = []
    errors: List[str] = []


class TrustReportView(BaseModel):
    case_id: str
    coverage: str
    fact_completeness: str
    privacy: str
    risk_level: str
    limitations: List[str] = []


class HealthResponse(BaseModel):
    status: str = "healthy"
    version: str = "1.0.0"


class ErrorResponse(BaseModel):
    error: str
    detail: str = ""
