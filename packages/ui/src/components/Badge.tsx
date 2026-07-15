import { cn } from '@/lib/utils'
import type { ReactNode } from 'react'

interface BadgeProps {
  children: ReactNode
  className?: string
}

export function Badge({ children, className }: BadgeProps) {
  return <span className={cn('badge', className)}>{children}</span>
}

import { stateBadge, riskBadge } from '@/lib/format'
import type { CaseState, RiskLevel } from '@/types'

export function StateBadge({ state }: { state: CaseState }) {
  return <Badge className={stateBadge(state)}>{state}</Badge>
}

export function RiskBadge({ risk }: { risk: RiskLevel }) {
  return <Badge className={riskBadge(risk)}>{risk}</Badge>
}
