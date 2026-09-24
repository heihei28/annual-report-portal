import type { Risk } from '../lib/types'

const STYLES: Record<Risk, string> = {
  low: 'bg-green-100 text-green-700',
  medium: 'bg-amber-100 text-amber-700',
  high: 'bg-red-100 text-red-700',
}

export default function RiskBadge({ level }: { level: Risk }) {
  return (
    <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ${STYLES[level]}`}>
      {level}
    </span>
  )
}