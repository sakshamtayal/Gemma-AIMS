import { useParams, Link } from 'react-router-dom'
import { useCase, useGenerateDraft } from '@/hooks'
import { AppLayout } from '@/layouts/AppLayout'
import { Card } from '@/components/Card'
import { Button } from '@/components/Button'
import { LoadingIndicator } from '@/components/Loading'
import { pushToast } from '@/components/Toast'
import { ArrowLeft, FileText, Copy, Download } from 'lucide-react'

export function DraftPage() {
  const { caseId } = useParams<{ caseId: string }>()
  const { data: caseData, isLoading } = useCase(caseId)
  const draftMut = useGenerateDraft(caseId!)

  const handleGenerate = async () => {
    try {
      const r = await draftMut.mutateAsync()
      pushToast({ type: 'success', title: 'Draft generated', message: r.draft.title })
      // Refetch will update caseData via invalidateQueries
    } catch (e) {
      pushToast({ type: 'error', title: 'Generation failed', message: (e as Error).message })
    }
  }

  const handleCopy = (text: string) => {
    navigator.clipboard.writeText(text)
    pushToast({ type: 'info', title: 'Copied to clipboard' })
  }

  if (isLoading) return <AppLayout caseId={caseId}><div className="p-8"><LoadingIndicator label="Loading case…" /></div></AppLayout>

  const drafts = caseData?.drafts || []

  return (
    <AppLayout caseId={caseId}>
      <div className="p-8 max-w-4xl mx-auto animate-fade-in space-y-6">
        <Link to={`/cases/${caseId}`} className="inline-flex items-center gap-1 text-sm text-text-secondary hover:text-text-primary">
          <ArrowLeft className="h-4 w-4" /> Back to Case
        </Link>

        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-text-primary flex items-center gap-2">
              <FileText className="h-6 w-6 text-accent" /> Drafts
            </h1>
            <p className="text-sm text-text-secondary mt-1">{caseData?.title}</p>
          </div>
          <Button variant="primary" onClick={handleGenerate} loading={draftMut.isPending}>
            <FileText className="h-4 w-4" /> Generate Draft
          </Button>
        </div>

        {drafts.length === 0 ? (
          <Card className="text-center py-12">
            <FileText className="h-10 w-10 text-text-muted mx-auto mb-2" />
            <p className="text-text-secondary text-sm">No drafts yet. Click "Generate Draft" to create a legal document.</p>
          </Card>
        ) : (
          <div className="space-y-4">
            {drafts.map((d) => (
              <Card key={d.id}>
                <div className="flex items-start justify-between mb-3">
                  <div>
                    <h3 className="text-base font-semibold text-text-primary">{d.title}</h3>
                    <div className="flex items-center gap-2 mt-1">
                      <span className="badge bg-bg-hover text-text-secondary">{d.draft_type}</span>
                      <span className={`badge ${d.status === 'approved' ? 'bg-success/20 text-success' : d.status === 'verified' ? 'bg-accent/20 text-accent' : 'bg-bg-hover text-text-muted'}`}>{d.status}</span>
                    </div>
                  </div>
                  <div className="flex gap-1">
                    <Button variant="ghost" onClick={() => handleCopy(d.content)}>
                      <Copy className="h-3.5 w-3.5" /> Copy
                    </Button>
                    <Button variant="ghost" onClick={() => {
                      const blob = new Blob([d.content], { type: 'text/plain' })
                      const url = URL.createObjectURL(blob)
                      const a = document.createElement('a')
                      a.href = url; a.download = `${d.title}.txt`; a.click()
                      URL.revokeObjectURL(url)
                    }}>
                      <Download className="h-3.5 w-3.5" /> Download
                    </Button>
                  </div>
                </div>
                <div className="bg-bg-primary border border-border-subtle rounded-md p-4 max-h-[500px] overflow-y-auto">
                  <pre className="text-sm text-text-secondary whitespace-pre-wrap font-sans">{d.content}</pre>
                </div>
              </Card>
            ))}
          </div>
        )}
      </div>
    </AppLayout>
  )
}
