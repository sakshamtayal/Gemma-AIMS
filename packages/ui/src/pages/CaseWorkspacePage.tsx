import { useParams, Link } from 'react-router-dom'
import { useCase, useResearch, useGenerateDraft, useVerify } from '@/hooks'
import { AppLayout } from '@/layouts/AppLayout'
import { Card } from '@/components/Card'
import { Button } from '@/components/Button'
import { StateBadge } from '@/components/Badge'
import { LoadingIndicator } from '@/components/Loading'
import { Timeline } from '@/components/Timeline'
import { TrustReportCard } from '@/components/TrustReportCard'
import { WorkflowStatusCard } from '@/components/WorkflowStatus'
import { pushToast } from '@/components/Toast'
import { formatDate } from '@/lib/format'
import { Search, FileText, Shield, MessageSquare, Paperclip } from 'lucide-react'
import { useState } from 'react'

export function CaseWorkspacePage() {
  const { caseId } = useParams<{ caseId: string }>()
  const { data: caseData, isLoading, error } = useCase(caseId)
  const research = useResearch(caseId!)
  const draft = useGenerateDraft(caseId!)
  const verify = useVerify(caseId!)
  const [message, setMessage] = useState('')

  if (isLoading) return <AppLayout caseId={caseId}><div className="p-8"><LoadingIndicator label="Loading case…" /></div></AppLayout>
  if (error) return <AppLayout caseId={caseId}><div className="p-8"><Card><p className="text-danger text-sm">Failed to load case: {(error as Error).message}</p></Card></div></AppLayout>
  if (!caseData) return <AppLayout caseId={caseId}><div className="p-8"><Card><p className="text-text-muted text-sm">Case not found.</p></Card></div></AppLayout>

  const handleResearch = async () => {
    try {
      await research.mutateAsync()
      pushToast({ type: 'success', title: 'Research started', message: 'Authorities retrieved.' })
    } catch (e) {
      pushToast({ type: 'error', title: 'Research failed', message: (e as Error).message })
    }
  }
  const handleDraft = async () => {
    try {
      await draft.mutateAsync()
      pushToast({ type: 'success', title: 'Draft generated' })
    } catch (e) {
      pushToast({ type: 'error', title: 'Draft failed', message: (e as Error).message })
    }
  }
  const handleVerify = async () => {
    try {
      await verify.mutateAsync()
      pushToast({ type: 'success', title: 'Verification complete' })
    } catch (e) {
      pushToast({ type: 'error', title: 'Verification failed', message: (e as Error).message })
    }
  }

  const handleSend = async () => {
    if (!message.trim()) return
    const msg = message
    setMessage('')
    try {
      await research.mutateAsync({ query: msg } as any)
      pushToast({ type: 'success', title: 'Question sent', message: msg })
    } catch (e) {
      pushToast({ type: 'error', title: 'Question failed', message: (e as Error).message })
    }
  }

  return (
    <AppLayout caseId={caseId}>
      <div className="h-screen flex flex-col">
        {/* Header */}
        <div className="border-b border-border bg-bg-secondary px-6 py-3 flex items-center justify-between">
          <div className="flex items-center gap-3 min-w-0">
            <h1 className="text-lg font-semibold text-text-primary truncate">{caseData.title}</h1>
            <StateBadge state={caseData.state} />
            <span className="text-xs text-text-muted">{caseData.jurisdiction}</span>
          </div>
          <div className="flex items-center gap-2">
            <Button variant="secondary" onClick={handleResearch} loading={research.isPending}>
              <Search className="h-4 w-4" /> Research
            </Button>
            <Button variant="secondary" onClick={handleDraft} loading={draft.isPending}>
              <FileText className="h-4 w-4" /> Draft
            </Button>
            <Button variant="primary" onClick={handleVerify} loading={verify.isPending}>
              <Shield className="h-4 w-4" /> Verify
            </Button>
          </div>
        </div>

        {/* Three-column workspace */}
        <div className="flex-1 flex overflow-hidden">
          {/* LEFT: Facts, Evidence, Timeline */}
          <div className="w-72 border-r border-border overflow-y-auto p-4 space-y-4">
            <Card title="Facts">
              {caseData.facts?.length ? (
                <div className="space-y-2">
                  {caseData.facts.map((f) => (
                    <div key={f.id} className="text-xs">
                      <div className="text-text-primary">{f.value}</div>
                      <div className="text-text-muted mt-0.5">
                        <span className="badge bg-bg-hover text-text-secondary mr-1">{f.status}</span>
                        {f.source}
                      </div>
                    </div>
                  ))}
                </div>
              ) : <p className="text-xs text-text-muted">No facts recorded.</p>}
            </Card>
            <Card title="Evidence">
              {caseData.evidence?.length ? (
                <div className="space-y-2">
                  {caseData.evidence.map((e) => (
                    <div key={e.id} className="flex items-start gap-2 text-xs">
                      <Paperclip className="h-3.5 w-3.5 text-text-muted mt-0.5" />
                      <div>
                        <div className="text-text-primary">{e.description}</div>
                        <div className="text-text-muted">{e.type}</div>
                      </div>
                    </div>
                  ))}
                </div>
              ) : <p className="text-xs text-text-muted">No evidence uploaded.</p>}
            </Card>
            <Card title="Timeline">
              <Timeline events={caseData.timeline || []} />
            </Card>
          </div>

          {/* CENTER: Conversation + Drafts */}
          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            <Card title="Conversation" action={<MessageSquare className="h-4 w-4 text-text-muted" />}>
              <div className="space-y-3 min-h-[200px]">
                <div className="text-sm text-text-secondary">
                  {caseData.description}
                </div>
                <div className="text-xs text-text-muted pt-2 border-t border-border-subtle">
                  Describe your legal problem above. The AI agent will analyze it and propose next steps.
                </div>
              </div>
              <div className="mt-4 flex gap-2">
                <input
                  className="input"
                  value={message}
                  onChange={(e) => setMessage(e.target.value)}
                  placeholder="Ask a follow-up question…"
                  onKeyDown={(e) => { if (e.key === 'Enter') handleSend() }}
                />
                <Button variant="primary" onClick={handleSend}>Send</Button>
              </div>
            </Card>

            {caseData.drafts?.length > 0 && (
              <Card title="Generated Drafts">
                <div className="space-y-3">
                  {caseData.drafts.map((d) => (
                    <div key={d.id} className="border border-border-subtle rounded-md p-3">
                      <div className="flex items-center justify-between mb-2">
                        <span className="text-sm font-medium text-text-primary">{d.title}</span>
                        <span className="badge bg-bg-hover text-text-secondary">{d.draft_type}</span>
                      </div>
                      <p className="text-xs text-text-secondary whitespace-pre-wrap line-clamp-6">{d.content}</p>
                      <Link to={`/cases/${caseData.id}/draft`} className="text-xs text-accent hover:underline mt-2 inline-block">
                        View full draft →
                      </Link>
                    </div>
                  ))}
                </div>
              </Card>
            )}
          </div>

          {/* RIGHT: Trust, Citations, Workflow */}
          <div className="w-80 border-l border-border overflow-y-auto p-4 space-y-4">
            <TrustReportCard report={caseData.trust_report} />
            <WorkflowStatusCard status={caseData.workflow_status} />
            <Card title="Citations">
              {caseData.trust_report ? (
                <p className="text-xs text-text-muted">See Trust Report for citation verification details.</p>
              ) : (
                <p className="text-xs text-text-muted">No citations yet. Run Research to retrieve authorities.</p>
              )}
            </Card>
            <Card title="Case Info">
              <div className="space-y-1 text-xs text-text-muted">
                <div>Created: {formatDate(caseData.created_at)}</div>
                <div>Updated: {formatDate(caseData.updated_at)}</div>
                <div>ID: <span className="font-mono">{caseData.id}</span></div>
              </div>
            </Card>
          </div>
        </div>
      </div>
    </AppLayout>
  )
}
