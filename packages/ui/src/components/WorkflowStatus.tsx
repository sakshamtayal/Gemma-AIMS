import type { WorkflowStatus } from '@/types'
import { Card } from './Card'
import { Badge } from './Badge'
import { Activity } from 'lucide-react'

export function WorkflowStatusCard({ status }: { status: WorkflowStatus | null }) {
  if (!status) {
    return <Card title="Workflow"><p className="text-sm text-text-muted">No active workflow.</p></Card>
  }
  const statusColor: Record<string, string> = {
    running: 'bg-accent/20 text-accent',
    suspended: 'bg-warning/20 text-warning',
    completed: 'bg-success/20 text-success',
    failed: 'bg-danger/20 text-danger',
    escalated: 'bg-danger/30 text-danger',
  }
  return (
    <Card title="Workflow Status">
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <span className="text-sm text-text-secondary flex items-center gap-1.5">
            <Activity className="h-3.5 w-3.5" />
            {status.current_state}
          </span>
          <Badge className={statusColor[status.status] || 'bg-bg-hover text-text-muted'}>
            {status.status}
          </Badge>
        </div>
        <div className="flex justify-between text-xs text-text-muted">
          <span>Step {status.steps_taken} / {status.max_steps}</span>
          <span>Last: {status.last_action}</span>
        </div>
        <div className="h-1.5 bg-bg-hover rounded-full overflow-hidden">
          <div
            className="h-full bg-accent rounded-full transition-all"
            style={{ width: `${(status.steps_taken / status.max_steps) * 100}%` }}
          />
        </div>
      </div>
    </Card>
  )
}
