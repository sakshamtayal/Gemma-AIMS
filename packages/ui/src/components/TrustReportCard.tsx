import type { TrustReport } from '@/types'
import { Card } from './Card'
import { TrustScore } from './TrustScore'
import { RiskBadge } from './Badge'
import { Shield, AlertTriangle, CheckCircle } from 'lucide-react'

export function TrustReportCard({ report }: { report: TrustReport | null }) {
  if (!report) {
    return (
      <Card title="Trust Report">
        <p className="text-sm text-text-muted py-2">No trust report generated yet.</p>
      </Card>
    )
  }
  return (
    <Card title="Trust Report" action={<RiskBadge risk={report.risk_level} />}>
      <div className="space-y-3">
        <div className="flex items-center gap-2">
          <Shield className="h-5 w-5 text-accent" />
          <TrustScore score={report.overall_score} label="Overall Trust" size="lg" />
        </div>
        <div className="space-y-2 pt-2 border-t border-border-subtle">
          <TrustScore score={report.dimensions.citation} label="Citation Coverage" size="sm" />
          <TrustScore score={report.dimensions.grounding} label="Claim Grounding" size="sm" />
          <TrustScore score={report.dimensions.hallucination} label="Hallucination Check" size="sm" />
          <TrustScore score={report.dimensions.pii} label="PII Safety" size="sm" />
          <TrustScore score={report.dimensions.disclaimer} label="Disclaimer Present" size="sm" />
          <TrustScore score={report.dimensions.consistency} label="Consistency" size="sm" />
        </div>
        {report.warnings.length > 0 && (
          <div className="pt-2 border-t border-border-subtle space-y-1">
            {report.warnings.map((w, i) => (
              <div key={i} className="flex items-start gap-1.5 text-xs text-warning">
                <AlertTriangle className="h-3 w-3 mt-0.5 flex-shrink-0" />
                <span>{w}</span>
              </div>
            ))}
          </div>
        )}
        {report.limitations.length > 0 && (
          <div className="pt-2 border-t border-border-subtle space-y-1">
            {report.limitations.slice(0, 3).map((l, i) => (
              <div key={i} className="flex items-start gap-1.5 text-xs text-text-muted">
                <CheckCircle className="h-3 w-3 mt-0.5 flex-shrink-0" />
                <span>{l}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </Card>
  )
}
