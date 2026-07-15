import type { RiskLevel, CaseState } from '@/types'

export function trustColor(score: number): string {
  if (score >= 0.85) return 'text-trust-high'
  if (score >= 0.6) return 'text-trust-medium'
  return 'text-trust-low'
}

export function trustBg(score: number): string {
  if (score >= 0.85) return 'bg-trust-high'
  if (score >= 0.6) return 'bg-trust-medium'
  return 'bg-trust-low'
}

export function riskBadge(risk: RiskLevel): string {
  switch (risk) {
    case 'routine': return 'badge bg-success/20 text-success'
    case 'sensitive': return 'badge bg-warning/20 text-warning'
    case 'high': return 'badge bg-warning/30 text-warning'
    case 'emergency': return 'badge bg-danger/20 text-danger'
  }
}

export function stateBadge(state: CaseState): string {
  switch (state) {
    case 'Intake': return 'badge bg-accent/20 text-accent'
    case 'Researching': return 'badge bg-accent-subtle/40 text-accent'
    case 'Planning': return 'badge bg-accent-subtle/30 text-text-secondary'
    case 'Drafting': return 'badge bg-warning/20 text-warning'
    case 'Review': return 'badge bg-success/20 text-success'
    case 'Closed': return 'badge bg-bg-hover text-text-muted'
    case 'Escalated': return 'badge bg-danger/20 text-danger'
    case 'Archived': return 'badge bg-bg-hover text-text-muted'
  }
}

export function formatDate(iso: string): string {
  if (!iso) return '—'
  const d = new Date(iso)
  return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' } as Intl.DateTimeFormatOptions)
}

export function formatDateTime(iso: string): string {
  if (!iso) return '—'
  const d = new Date(iso)
  return d.toLocaleString('en-IN', {
    day: 'numeric', month: 'short', year: 'numeric',
    hour: '2-digit', minute: '2-digit',
  } as Intl.DateTimeFormatOptions)
}

export function formatScore(score: number): string {
  return `${(score * 100).toFixed(1)}%`
}
