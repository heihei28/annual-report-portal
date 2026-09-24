import type { ReportStatus } from '../lib/reportTypes'

const STYLES: Record<ReportStatus, string> = {
  draft: 'bg-slate-100 text-slate-700',
  submitted: 'bg-amber-100 text-amber-700',
  approved: 'bg-green-100 text-green-700',
}

export default function StatusBadge({ status }: { status: ReportStatus }) {
  return <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ${STYLES[status]}`}>{status}</span>
}