// ── Domain types mirrored from backend API contract ──────────────────────────
// UI NEVER imports Python packages. These types mirror the JSON the API returns.

export interface Case {
  id: string
  title: string
  description: string
  jurisdiction: Jurisdiction
  state: CaseState
  created_at: string
  updated_at: string
  facts: Fact[]
  evidence: Evidence[]
  timeline: TimelineEvent[]
  drafts: Draft[]
  trust_report: TrustReport | null
  workflow_status: WorkflowStatus | null
}

export type Jurisdiction = 'IN' | 'IN-DL' | 'IN-MH' | 'IN-KA' | 'IN-TN' | 'IN-WB' | 'IN-GJ' | 'IN-UP' | 'IN-RJ'

export type CaseState =
  | 'Intake'
  | 'Researching'
  | 'Planning'
  | 'Drafting'
  | 'Review'
  | 'Closed'
  | 'Escalated'
  | 'Archived'

export interface Fact {
  id: string
  value: string
  status: 'pending' | 'confirmed' | 'corrected'
  source: string
  created_at: string
}

export interface Evidence {
  id: string
  type: 'document' | 'testimony' | 'photograph' | 'other'
  description: string
  citation_id: string | null
  added_at: string
}

export interface TimelineEvent {
  id: string
  event_date: string
  description: string
  event_type: 'filing' | 'hearing' | 'submission' | 'order' | 'other'
}

export interface Draft {
  id: string
  draft_type: 'legal_notice' | 'rti' | 'complaint' | 'response'
  title: string
  content: string
  status: 'pending' | 'verified' | 'approved' | 'rejected'
  created_at: string
}

export interface Citation {
  id: string
  statute: string
  section: string
  text: string
  jurisdiction: string
  effective_date: string | null
  verified: boolean
  integrity_ok: boolean
}

export interface TrustReport {
  id: string
  overall_score: number
  risk_level: RiskLevel
  dimensions: TrustDimensions
  warnings: string[]
  limitations: string[]
  coverage: string
  freshness: string
  fact_completeness: string
  privacy: string
}

export interface TrustDimensions {
  citation: number
  grounding: number
  hallucination: number
  pii: number
  disclaimer: number
  consistency: number
}

export type RiskLevel = 'routine' | 'sensitive' | 'high' | 'emergency'

export interface WorkflowStatus {
  current_state: string
  steps_taken: number
  max_steps: number
  last_action: string
  status: 'running' | 'suspended' | 'completed' | 'failed' | 'escalated'
}

// ── API request/response types ───────────────────────────────────────────────

export interface CreateCaseRequest {
  title: string
  description: string
  jurisdiction: Jurisdiction
}

export interface ResearchResponse {
  case_id: string
  authorities: Citation[]
  statutes: Citation[]
  sections: RetrievedSection[]
  retrieved_context: RetrievedContext[]
}

export interface RetrievedSection {
  chunk_id: string
  source_collection: string
  title: string
  content: string
  hierarchy: string
  cross_references: string[]
}

export interface RetrievedContext {
  chunk_id: string
  source: string
  content: string
  score: number
}

export interface DraftResponse {
  case_id: string
  draft: Draft
}

export interface VerifyResponse {
  case_id: string
  trust_report: TrustReport
}

export interface HealthStatus {
  status: 'healthy' | 'degraded' | 'unhealthy'
  version: string
  packages: Record<string, string>
}

export interface ApiError {
  error: string
  detail?: string
  code?: string
}
