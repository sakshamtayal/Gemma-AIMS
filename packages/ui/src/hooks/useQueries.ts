import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { apiClient } from '@/api'
import type { CreateCaseRequest } from '@/types'

// ── Query keys ───────────────────────────────────────────────────────────────
export const queryKeys = {
  health: ['health'] as const,
  cases: ['cases'] as const,
  case: (id: string) => ['cases', id] as const,
  trustReport: (id: string) => ['cases', id, 'trust-report'] as const,
}

// ── Queries ──────────────────────────────────────────────────────────────────

export function useHealth() {
  return useQuery({
    queryKey: queryKeys.health,
    queryFn: () => apiClient.health(),
    staleTime: 30_000,
  })
}

export function useCases() {
  return useQuery({
    queryKey: queryKeys.cases,
    queryFn: () => apiClient.listCases(),
  })
}

export function useCase(caseId: string | undefined) {
  return useQuery({
    queryKey: caseId ? queryKeys.case(caseId) : ['cases', 'undefined'],
    queryFn: () => apiClient.getCase(caseId!),
    enabled: !!caseId,
  })
}

export function useTrustReport(caseId: string | undefined) {
  return useQuery({
    queryKey: caseId ? queryKeys.trustReport(caseId) : ['trust', 'undefined'],
    queryFn: async () => {
      try {
        return await apiClient.getTrustReport(caseId!)
      } catch (e: any) {
        // 404 = no report yet — treat as null instead of error
        if (e?.status === 404) return null
        throw e
      }
    },
    enabled: !!caseId,
    retry: false,
  })
}

// ── Mutations ────────────────────────────────────────────────────────────────

export function useCreateCase() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (data: CreateCaseRequest) => apiClient.createCase(data),
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.cases }),
  })
}

export function useResearch(caseId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => apiClient.research(caseId),
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.case(caseId) }),
  })
}

export function useGenerateDraft(caseId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => apiClient.generateDraft(caseId),
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.case(caseId) }),
  })
}

export function useVerify(caseId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => apiClient.verify(caseId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: queryKeys.case(caseId) })
      qc.invalidateQueries({ queryKey: queryKeys.trustReport(caseId) })
    },
  })
}

export function useFollowUp(caseId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (message: string) => apiClient.followUp(caseId, message),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: queryKeys.case(caseId) })
    },
  })
}
