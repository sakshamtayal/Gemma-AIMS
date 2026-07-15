import { useParams, Link } from 'react-router-dom'
import { useCase, useResearch } from '@/hooks'
import { AppLayout } from '@/layouts/AppLayout'
import { Card } from '@/components/Card'
import { Button } from '@/components/Button'
import { LoadingIndicator } from '@/components/Loading'
import { CitationCard } from '@/components/CitationCard'
import { pushToast } from '@/components/Toast'
import type { RetrievedSection } from '@/types'
import { ArrowLeft, Search, BookOpen, Scale, FileText } from 'lucide-react'
import { useState } from 'react'

export function ResearchPage() {
  const { caseId } = useParams<{ caseId: string }>()
  const { data: caseData, isLoading } = useCase(caseId)
  const research = useResearch(caseId!)
  const [result, setResult] = useState<Awaited<ReturnType<typeof research.mutateAsync>> | null>(null)

  const handleResearch = async () => {
    try {
      const r = await research.mutateAsync()
      setResult(r)
      pushToast({ type: 'success', title: 'Research complete', message: `${r.authorities.length} authorities found` })
    } catch (e) {
      pushToast({ type: 'error', title: 'Research failed', message: (e as Error).message })
    }
  }

  if (isLoading) return <AppLayout caseId={caseId}><div className="p-8"><LoadingIndicator label="Loading case…" /></div></AppLayout>

  const sections = result?.sections || []
  const authorities = result?.authorities || []
  const statutes = result?.statutes || []
  const context = result?.retrieved_context || []

  return (
    <AppLayout caseId={caseId}>
      <div className="p-8 max-w-5xl mx-auto animate-fade-in space-y-6">
        <Link to={`/cases/${caseId}`} className="inline-flex items-center gap-1 text-sm text-text-secondary hover:text-text-primary">
          <ArrowLeft className="h-4 w-4" /> Back to Case
        </Link>

        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-text-primary flex items-center gap-2">
              <Search className="h-6 w-6 text-accent" /> Research
            </h1>
            <p className="text-sm text-text-secondary mt-1">{caseData?.title}</p>
          </div>
          <Button variant="primary" onClick={handleResearch} loading={research.isPending}>
            <Search className="h-4 w-4" /> Run Research
          </Button>
        </div>

        {sections.length > 0 && (
          <div>
            <h2 className="text-sm font-semibold text-text-secondary mb-3 uppercase tracking-wider flex items-center gap-1.5">
              <BookOpen className="h-4 w-4" /> Retrieved Sections
            </h2>
            <div className="space-y-3">
              {sections.map((s: RetrievedSection) => (
                <Card key={s.chunk_id}>
                  <div className="flex items-start justify-between mb-2">
                    <div>
                      <span className="text-sm font-medium text-text-primary">{s.title}</span>
                      <span className="text-xs text-text-muted ml-2">{s.source_collection}</span>
                    </div>
                  </div>
                  {s.hierarchy && <p className="text-xs text-text-muted mb-2">{s.hierarchy}</p>}
                  <p className="text-sm text-text-secondary whitespace-pre-wrap">{s.content}</p>
                  {s.cross_references?.length > 0 && (
                    <div className="mt-2 pt-2 border-t border-border-subtle flex flex-wrap gap-1">
                      {s.cross_references.map((ref) => (
                        <span key={ref} className="badge bg-bg-hover text-text-muted">{ref}</span>
                      ))}
                    </div>
                  )}
                </Card>
              ))}
            </div>
          </div>
        )}

        {authorities.length > 0 && (
          <div>
            <h2 className="text-sm font-semibold text-text-secondary mb-3 uppercase tracking-wider flex items-center gap-1.5">
              <Scale className="h-4 w-4" /> Authorities ({authorities.length})
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {authorities.map((c) => <CitationCard key={c.id} citation={c} />)}
            </div>
          </div>
        )}

        {statutes.length > 0 && (
          <div>
            <h2 className="text-sm font-semibold text-text-secondary mb-3 uppercase tracking-wider flex items-center gap-1.5">
              <FileText className="h-4 w-4" /> Statutes ({statutes.length})
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {statutes.map((c) => <CitationCard key={c.id} citation={c} />)}
            </div>
          </div>
        )}

        {context.length > 0 && (
          <div>
            <h2 className="text-sm font-semibold text-text-secondary mb-3 uppercase tracking-wider">AI Analysis</h2>
            <div className="space-y-2">
              {context.map((ctx) => (
                <Card key={ctx.chunk_id}>
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-xs text-text-muted">{ctx.source}</span>
                    {ctx.chunk_id !== 'ai-response' && (
                      <span className="text-xs font-mono text-accent">{(ctx.score * 100).toFixed(1)}%</span>
                    )}
                  </div>
                  <p className="text-sm text-text-secondary whitespace-pre-wrap">{ctx.content}</p>
                </Card>
              ))}
            </div>
          </div>
        )}

        {!result && !research.isPending && (
          <Card className="text-center py-12">
            <Search className="h-10 w-10 text-text-muted mx-auto mb-2" />
            <p className="text-text-secondary text-sm">Click "Run Research" to retrieve authorities, statutes, and relevant context.</p>
          </Card>
        )}
      </div>
    </AppLayout>
  )
}
