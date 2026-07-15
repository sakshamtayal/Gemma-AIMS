import type { TimelineEvent } from '@/types'
import { formatDate } from '@/lib/format'
import { cn } from '@/lib/utils'

const typeColors: Record<string, string> = {
  filing: 'bg-accent',
  hearing: 'bg-warning',
  submission: 'bg-success',
  order: 'bg-accent',
  other: 'bg-text-muted',
}

export function Timeline({ events }: { events: TimelineEvent[] }) {
  if (!events.length) {
    return <p className="text-sm text-text-muted py-4">No timeline events yet.</p>
  }
  return (
    <div className="relative pl-6 space-y-4">
      <div className="absolute left-2 top-1 bottom-1 w-px bg-border" />
      {events.map((e) => (
        <div key={e.id} className="relative">
          <div className={cn('absolute -left-4 top-1 h-3 w-3 rounded-full', typeColors[e.event_type] || 'bg-text-muted')} />
          <div className="text-sm text-text-primary">{e.description}</div>
          <div className="text-xs text-text-muted mt-0.5">{formatDate(e.event_date)}</div>
        </div>
      ))}
    </div>
  )
}
