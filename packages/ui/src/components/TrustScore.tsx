import { cn } from '@/lib/utils'
import { trustColor, trustBg, formatScore } from '@/lib/format'

interface TrustScoreProps {
  score: number
  label?: string
  showValue?: boolean
  size?: 'sm' | 'md' | 'lg'
}

export function TrustScore({ score, label, showValue = true, size = 'md' }: TrustScoreProps) {
  const sizes = {
    sm: { bar: 'h-1.5', text: 'text-xs', num: 'text-sm' },
    md: { bar: 'h-2', text: 'text-sm', num: 'text-base' },
    lg: { bar: 'h-3', text: 'text-base', num: 'text-2xl' },
  }
  const s = sizes[size]
  return (
    <div className="space-y-1">
      {label && <div className={cn(s.text, 'text-text-secondary')}>{label}</div>}
      <div className="flex items-center gap-2">
        <div className="flex-1 bg-bg-hover rounded-full overflow-hidden">
          <div
            className={cn(trustBg(score), s.bar, 'rounded-full transition-all')}
            style={{ width: `${score * 100}%` }}
          />
        </div>
        {showValue && (
          <span className={cn(s.num, 'font-mono font-semibold', trustColor(score))}>
            {formatScore(score)}
          </span>
        )}
      </div>
    </div>
  )
}
