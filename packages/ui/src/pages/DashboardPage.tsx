import { Link } from 'react-router-dom'
import { useCases } from '@/hooks'
import { Card } from '@/components/Card'
import { StateBadge, RiskBadge } from '@/components/Badge'
import { CardSkeleton } from '@/components/Loading'
import { Button } from '@/components/Button'
import { TrustScore } from '@/components/TrustScore'
import { formatDate } from '@/lib/format'
import { FolderPlus, FolderOpen, FileText, Shield, Search, Scale } from 'lucide-react'

const quickActions = [
  { label: 'New Case', to: '/cases/new', icon: FolderPlus, desc: 'Start a new legal matter' },
  { label: 'Research', to: '/', icon: Search, desc: 'Search statutes & judgments' },
  { label: 'Drafts', to: '/', icon: FileText, desc: 'Generate legal documents' },
  { label: 'Verify', to: '/', icon: Shield, desc: 'Run trust verification' },
]

export function DashboardPage() {
  const { data: cases, isLoading, error } = useCases()

  if (error) {
    return (
      <div className="p-8">
        <Card><p className="text-danger text-sm">Failed to load cases: {(error as Error).message}</p></Card>
      </div>
    )
  }

  const recent = (cases || []).slice(0, 5)

  return (
    <div className="p-8 max-w-7xl mx-auto space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-text-primary flex items-center gap-2">
            <Scale className="h-7 w-7 text-accent" />
            Dashboard
          </h1>
          <p className="text-sm text-text-secondary mt-1">AI Legal Agent — Offline-first</p>
        </div>
        <Link to="/cases/new"><Button variant="primary"><FolderPlus className="h-4 w-4" /> New Case</Button></Link>
      </div>

      {/* Quick Actions */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {quickActions.map((a) => (
          <Link key={a.label} to={a.to}>
            <Card className="hover:border-strong transition-colors cursor-pointer">
              <div className="flex items-center gap-3">
                <div className="h-9 w-9 rounded-md bg-bg-tertiary flex items-center justify-center">
                  <a.icon className="h-5 w-5 text-accent" />
                </div>
                <div>
                  <div className="text-sm font-medium text-text-primary">{a.label}</div>
                  <div className="text-xs text-text-muted">{a.desc}</div>
                </div>
              </div>
            </Card>
          </Link>
        ))}
      </div>

      {/* Recent Cases */}
      <div>
        <h2 className="text-sm font-semibold text-text-secondary mb-3 uppercase tracking-wider">Recent Cases</h2>
        {isLoading ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {[1, 2, 3].map((i) => <CardSkeleton key={i} />)}
          </div>
        ) : recent.length === 0 ? (
          <Card className="text-center py-12">
            <FolderOpen className="h-10 w-10 text-text-muted mx-auto mb-2" />
            <p className="text-text-secondary text-sm">No cases yet. Create your first case to begin.</p>
          </Card>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {recent.map((c) => (
              <Link key={c.id} to={`/cases/${c.id}`}>
                <Card className="hover:border-strong transition-colors h-full">
                  <div className="flex items-start justify-between mb-2">
                    <h3 className="text-sm font-semibold text-text-primary line-clamp-1">{c.title}</h3>
                    <StateBadge state={c.state} />
                  </div>
                  <p className="text-xs text-text-secondary line-clamp-2 mb-3">{c.description}</p>
                  <div className="flex items-center justify-between text-xs text-text-muted">
                    <span>{formatDate(c.updated_at)}</span>
                    <span>{c.jurisdiction}</span>
                  </div>
                  {c.trust_report && (
                    <div className="mt-3 pt-3 border-t border-border-subtle">
                      <TrustScore score={c.trust_report.overall_score} label="Trust" size="sm" />
                    </div>
                  )}
                </Card>
              </Link>
            ))}
          </div>
        )}
      </div>

      {/* Recent Research / Drafts / Trust Reports summary */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Card title="Recent Research">
          <div className="space-y-2">
            {recent.filter((c) => c.state === 'Researching' || c.state === 'Planning').slice(0, 3).map((c) => (
              <Link key={c.id} to={`/cases/${c.id}/research`} className="block text-sm text-text-secondary hover:text-text-primary truncate">
                {c.title}
              </Link>
            ))}
            {recent.length === 0 && <p className="text-xs text-text-muted">No research in progress.</p>}
          </div>
        </Card>
        <Card title="Recent Drafts">
          <div className="space-y-2">
            {recent.flatMap((c) => c.drafts || []).slice(0, 3).map((d) => (
              <div key={d.id} className="text-sm text-text-secondary truncate">{d.title}</div>
            ))}
            {recent.flatMap((c) => c.drafts || []).length === 0 && <p className="text-xs text-text-muted">No drafts generated.</p>}
          </div>
        </Card>
        <Card title="Trust Reports">
          <div className="space-y-2">
            {recent.filter((c) => c.trust_report).slice(0, 3).map((c) => (
              <Link key={c.id} to={`/cases/${c.id}/trust`} className="flex items-center justify-between text-sm text-text-secondary hover:text-text-primary">
                <span className="truncate">{c.title}</span>
                {c.trust_report && <RiskBadge risk={c.trust_report.risk_level} />}
              </Link>
            ))}
            {recent.filter((c) => c.trust_report).length === 0 && <p className="text-xs text-text-muted">No trust reports yet.</p>}
          </div>
        </Card>
      </div>
    </div>
  )
}
