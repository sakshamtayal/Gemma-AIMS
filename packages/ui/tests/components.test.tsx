import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { Button } from '@/components/Button'
import { Badge, StateBadge, RiskBadge } from '@/components/Badge'
import { Card } from '@/components/Card'
import { TrustScore } from '@/components/TrustScore'
import { Timeline } from '@/components/Timeline'
import { LoadingIndicator, Skeleton } from '@/components/Loading'
import { CitationCard } from '@/components/CitationCard'
import { TrustReportCard } from '@/components/TrustReportCard'
import { WorkflowStatusCard } from '@/components/WorkflowStatus'
import type { Citation, TrustReport, WorkflowStatus, TimelineEvent } from '@/types'

describe('Button', () => {
  it('renders children', () => {
    render(<Button>Click me</Button>)
    expect(screen.getByText('Click me')).toBeInTheDocument()
  })

  it('shows loading spinner', () => {
    render(<Button loading>Loading</Button>)
    expect(screen.getByText('Loading')).toBeInTheDocument()
  })

  it('is disabled when loading', () => {
    render(<Button loading>Load</Button>)
    expect(screen.getByRole('button')).toBeDisabled()
  })
})

describe('Badge', () => {
  it('renders basic badge', () => {
    render(<Badge>Test</Badge>)
    expect(screen.getByText('Test')).toBeInTheDocument()
  })

  it('StateBadge renders state name', () => {
    render(<StateBadge state="Intake" />)
    expect(screen.getByText('Intake')).toBeInTheDocument()
  })

  it('RiskBadge renders risk level', () => {
    render(<RiskBadge risk="emergency" />)
    expect(screen.getByText('emergency')).toBeInTheDocument()
  })
})

describe('Card', () => {
  it('renders children', () => {
    render(<Card>Content</Card>)
    expect(screen.getByText('Content')).toBeInTheDocument()
  })

  it('renders title when provided', () => {
    render(<Card title="My Card">Body</Card>)
    expect(screen.getByText('My Card')).toBeInTheDocument()
  })
})

describe('TrustScore', () => {
  it('renders score as percentage', () => {
    render(<TrustScore score={0.85} />)
    expect(screen.getByText('85.0%')).toBeInTheDocument()
  })

  it('renders label', () => {
    render(<TrustScore score={0.5} label="Overall" />)
    expect(screen.getByText('Overall')).toBeInTheDocument()
  })
})

describe('Timeline', () => {
  it('renders empty state', () => {
    render(<Timeline events={[]} />)
    expect(screen.getByText(/No timeline events/)).toBeInTheDocument()
  })

  it('renders events', () => {
    const events: TimelineEvent[] = [
      { id: '1', event_date: '2024-01-01', description: 'Filed complaint', event_type: 'filing' },
      { id: '2', event_date: '2024-02-01', description: 'Hearing scheduled', event_type: 'hearing' },
    ]
    render(<Timeline events={events} />)
    expect(screen.getByText('Filed complaint')).toBeInTheDocument()
    expect(screen.getByText('Hearing scheduled')).toBeInTheDocument()
  })
})

describe('Loading', () => {
  it('LoadingIndicator shows label', () => {
    render(<LoadingIndicator label="Loading case…" />)
    expect(screen.getByText('Loading case…')).toBeInTheDocument()
  })

  it('Skeleton renders', () => {
    const { container } = render(<Skeleton className="h-4 w-20" />)
    expect(container.firstChild).toBeInTheDocument()
  })
})

describe('CitationCard', () => {
  it('renders verified citation', () => {
    const citation: Citation = {
      id: 'c1', statute: 'BNS', section: '302', text: 'Punishment for murder',
      jurisdiction: 'IN', effective_date: '2024-01-01', verified: true, integrity_ok: true,
    }
    render(<CitationCard citation={citation} />)
    expect(screen.getByText('BNS')).toBeInTheDocument()
    expect(screen.getByText(/Verified/)).toBeInTheDocument()
  })

  it('renders failed citation', () => {
    const citation: Citation = {
      id: 'c2', statute: 'RTI', section: '8', text: 'Exemptions',
      jurisdiction: 'IN', effective_date: null, verified: false, integrity_ok: false,
    }
    render(<CitationCard citation={citation} />)
    expect(screen.getByText(/Failed/)).toBeInTheDocument()
  })
})

describe('TrustReportCard', () => {
  it('renders empty state', () => {
    render(<TrustReportCard report={null} />)
    expect(screen.getByText(/No trust report/)).toBeInTheDocument()
  })

  it('renders report with score', () => {
    const report: TrustReport = {
      id: 't1', overall_score: 0.92, risk_level: 'routine',
      dimensions: { citation: 0.9, grounding: 0.95, hallucination: 0.9, pii: 1.0, disclaimer: 1.0, consistency: 0.85 },
      warnings: [], limitations: [], coverage: '5/5 citations', freshness: '2024-01-01',
      fact_completeness: '3/3', privacy: 'clean',
    }
    render(<TrustReportCard report={report} />)
    expect(screen.getByText('92.0%')).toBeInTheDocument()
    expect(screen.getByText('routine')).toBeInTheDocument()
  })
})

describe('WorkflowStatusCard', () => {
  it('renders empty state', () => {
    render(<WorkflowStatusCard status={null} />)
    expect(screen.getByText(/No active workflow/)).toBeInTheDocument()
  })

  it('renders running status', () => {
    const status: WorkflowStatus = {
      current_state: 'Researching', steps_taken: 3, max_steps: 10,
      last_action: 'search_laws', status: 'running',
    }
    render(<WorkflowStatusCard status={status} />)
    expect(screen.getByText('Researching')).toBeInTheDocument()
    expect(screen.getByText('running')).toBeInTheDocument()
    expect(screen.getByText(/Step 3 \/ 10/)).toBeInTheDocument()
  })
})
