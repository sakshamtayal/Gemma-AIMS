import { useParams, Link } from 'react-router-dom'
import { useCase, useVerify, useTrustReport } from '@/hooks'
import { AppLayout } from '@/layouts/AppLayout'
import { Card } from '@/components/Card'
import { Button } from '@/components/Button'
import { LoadingIndicator } from '@/components/Loading'
import { TrustReportCard } from '@/components/TrustReportCard'
import { TrustScore } from '@/components/TrustScore'
import { pushToast } from '@/components/Toast'
import { ArrowLeft, Shield, ShieldCheck, ShieldAlert, ShieldX } from 'lucide-react'

export function TrustReportPage() {
  const { caseId } = useParams<{ caseId: string }>()
  const { data: caseData, isLoading } = useCase(caseId)
  const verify = useVerify(caseId!)
  const { data: report, refetch } = useTrustReport(caseId)

  const handleVerify = async () => {
    try {
      await verify.mutateAsync()
      await refetch()
      pushToast({ type: 'success', title: 'Verification complete', message: 'Trust report updated.' })
    } catch (e) {
      pushToast({ type: 'error', title: 'Verification failed', message: (e as Error).message })
    }
  }

  if (isLoading) return <AppLayout caseId={caseId}><div className="p-8"><LoadingIndicator label="Loading case…" /></div></AppLayout>

  const trustReport = report || caseData?.trust_report || null
  const overall = trustReport?.overall_score ?? 0
  const Icon = overall >= 0.85 ? ShieldCheck : overall >= 0.6 ? ShieldAlert : ShieldX
  const iconColor = overall >= 0.85 ? 'text-success' : overall >= 0.6 ? 'text-warning' : 'text-danger'

  return (
    <AppLayout caseId={caseId}>
      <div className="p-8 max-w-3xl mx-auto animate-fade-in space-y-6">
        <Link to={`/cases/${caseId}`} className="inline-flex items-center gap-1 text-sm text-text-secondary hover:text-text-primary">
          <ArrowLeft className="h-4 w-4" /> Back to Case
        </Link>

        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-text-primary flex items-center gap-2">
              <Shield className="h-6 w-6 text-accent" /> Trust Report
            </h1>
            <p className="text-sm text-text-secondary mt-1">{caseData?.title}</p>
          </div>
          <Button variant="primary" onClick={handleVerify} loading={verify.isPending}>
            <Shield className="h-4 w-4" /> Run Verification
          </Button>
        </div>

        {trustReport ? (
          <>
            {/* Hero score */}
            <Card className="text-center py-8">
              <Icon className={`h-16 w-16 mx-auto mb-3 ${iconColor}`} />
              <div className={`text-4xl font-bold font-mono ${iconColor}`}>{(overall * 100).toFixed(1)}%</div>
              <p className="text-sm text-text-secondary mt-2">Overall Trust Score</p>
              <div className="mt-2 inline-flex">
                <span className={`badge ${trustReport.risk_level === 'routine' ? 'bg-success/20 text-success' : trustReport.risk_level === 'emergency' ? 'bg-danger/20 text-danger' : 'bg-warning/20 text-warning'}`}>
                  Risk: {trustReport.risk_level}
                </span>
              </div>
            </Card>

            {/* Detailed report */}
            <TrustReportCard report={trustReport} />

            {/* Dimension breakdown */}
            <Card title="Score Breakdown">
              <div className="space-y-3">
                <TrustScore score={trustReport.dimensions.citation} label="Citation Coverage" />
                <TrustScore score={trustReport.dimensions.grounding} label="Claim Grounding" />
                <TrustScore score={trustReport.dimensions.hallucination} label="Hallucination Check" />
                <TrustScore score={trustReport.dimensions.pii} label="PII Safety" />
                <TrustScore score={trustReport.dimensions.disclaimer} label="Disclaimer Present" />
                <TrustScore score={trustReport.dimensions.consistency} label="Consistency" />
              </div>
            </Card>

            {/* Coverage info */}
            <Card title="Verification Details">
              <div className="space-y-2 text-sm">
                <div className="flex justify-between"><span className="text-text-secondary">Coverage</span><span className="text-text-primary">{trustReport.coverage}</span></div>
                <div className="flex justify-between"><span className="text-text-secondary">Fact Completeness</span><span className="text-text-primary">{trustReport.fact_completeness}</span></div>
                <div className="flex justify-between"><span className="text-text-secondary">Privacy</span><span className="text-text-primary">{trustReport.privacy}</span></div>
                <div className="flex justify-between"><span className="text-text-secondary">Freshness</span><span className="text-text-primary">{trustReport.freshness}</span></div>
              </div>
            </Card>
          </>
        ) : (
          <Card className="text-center py-12">
            <Shield className="h-10 w-10 text-text-muted mx-auto mb-2" />
            <p className="text-text-secondary text-sm">No trust report yet. Click "Run Verification" to generate one.</p>
          </Card>
        )}
      </div>
    </AppLayout>
  )
}
