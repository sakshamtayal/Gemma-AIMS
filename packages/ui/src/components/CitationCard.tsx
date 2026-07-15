import type { Citation } from '@/types'
import { Card } from './Card'
import { Badge } from './Badge'
import { CheckCircle, XCircle, FileText } from 'lucide-react'

export function CitationCard({ citation }: { citation: Citation }) {
  const ok = citation.verified && citation.integrity_ok
  return (
    <Card className="space-y-2">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          <FileText className="h-4 w-4 text-text-muted" />
          <span className="text-sm font-medium text-text-primary">{citation.statute}</span>
          <span className="text-xs text-text-muted">§ {citation.section}</span>
        </div>
        {ok ? (
          <Badge className="bg-success/20 text-success"><CheckCircle className="h-3 w-3 mr-1" />Verified</Badge>
        ) : (
          <Badge className="bg-danger/20 text-danger"><XCircle className="h-3 w-3 mr-1" />Failed</Badge>
        )}
      </div>
      <p className="text-xs text-text-secondary line-clamp-3">{citation.text}</p>
      <div className="flex items-center gap-3 text-xs text-text-muted">
        <span>Jurisdiction: {citation.jurisdiction}</span>
        {citation.effective_date && <span>Effective: {citation.effective_date}</span>}
      </div>
    </Card>
  )
}
