const TONES = {
  default: 'text-slate-900',
  good: 'text-green-600',
  warn: 'text-amber-600',
  bad: 'text-red-600',
}

interface Props {
  label: string
  value: string | number
  tone?: keyof typeof TONES
}

export default function KpiCard({ label, value, tone = 'default' }: Props) {
  return (
    <div className="rounded-xl bg-white p-4 shadow-sm">
      <div className="text-xs uppercase text-slate-400">{label}</div>
      <div className={`mt-1 text-2xl font-bold ${TONES[tone]}`}>{value}</div>
    </div>
  )
}