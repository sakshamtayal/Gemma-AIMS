import type {
  Case,
  CreateCaseRequest,
  ResearchResponse,
  DraftResponse,
  VerifyResponse,
  TrustReport,
  HealthStatus,
  ApiError,
} from '@/types'

const BASE_URL = import.meta.env.VITE_API_URL || '/api'

export class ApiClientError extends Error {
  constructor(
    public status: number,
    public body: ApiError | string,
  ) {
    super(typeof body === 'string' ? body : body.error)
    this.name = 'ApiClientError'
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const url = `${BASE_URL}${path}`
  const res = await fetch(url, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
  })

  if (!res.ok) {
    let body: ApiError | string
    try {
      body = await res.json()
    } catch {
      body = res.statusText || `HTTP ${res.status}`
    }
    throw new ApiClientError(res.status, body)
  }

  if (res.status === 204) {
    return undefined as T
  }
  return res.json() as Promise<T>
}

export const apiClient = {
  // ── Health ──────────────────────────────────────────────────────────────
  health: () => request<HealthStatus>('/health'),

  // ── Cases ───────────────────────────────────────────────────────────────
  listCases: () => request<Case[]>('/cases'),

  getCase: (id: string) => request<Case>(`/cases/${id}`),

  createCase: (data: CreateCaseRequest) =>
    request<Case>('/cases', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  // ── Case actions ────────────────────────────────────────────────────────
  research: (caseId: string) =>
    request<ResearchResponse>(`/cases/${caseId}/research`, { method: 'POST' }),

  generateDraft: (caseId: string) =>
    request<DraftResponse>(`/cases/${caseId}/draft`, { method: 'POST' }),

  verify: (caseId: string) =>
    request<VerifyResponse>(`/cases/${caseId}/verify`, { method: 'POST' }),

  followUp: (caseId: string, message: string) =>
    request<ResearchResponse>(`/cases/${caseId}/followup`, {
      method: 'POST',
      body: JSON.stringify({ message }),
    }),

  getTrustReport: (caseId: string) =>
    request<TrustReport>(`/cases/${caseId}/trust-report`),
}
