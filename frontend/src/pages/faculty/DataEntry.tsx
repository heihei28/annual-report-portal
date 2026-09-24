import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '../../lib/api'
import type { OfferingSummary } from '../../lib/types'
import type { ImportJob } from '../../lib/ingestTypes'
import AttendanceEntry from './AttendanceEntry'
import BulkUpload from './BulkUpload'
import MarksEntry from './MarksEntry'

type Tab = 'marks' | 'attendance' | 'upload'
const TABS: { key: Tab; label: string }[] = [
  { key: 'marks', label: 'Enter marks' },
  { key: 'attendance', label: 'Mark attendance' },
  { key: 'upload', label: 'Upload CSV / Excel' },
]

export default function DataEntry() {
  const [tab, setTab] = useState<Tab>('marks')
  const [picked, setPicked] = useState<number | null>(null)

  const offerings = useQuery({
    queryKey: ['offerings'],
    queryFn: () => api<OfferingSummary[]>('/api/faculty/offerings'),
  })
  const history = useQuery({
    queryKey: ['imports'],
    queryFn: () => api<ImportJob[]>('/api/ingest/history'),
  })

  const current = picked ?? offerings.data?.[0]?.id ?? null

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Data Entry</h1>
        <p className="text-slate-500">Enter marks and attendance by hand or upload a file. Dashboards and alerts update automatically.</p>
      </div>

      {offerings.isLoading && <p className="text-slate-500">Loading classes...</p>}
      {offerings.error && <p className="text-red-600">{(offerings.error as Error).message}</p>}
      {offerings.data && offerings.data.length === 0 && (
        <p className="rounded-xl bg-white p-6 text-slate-500">No classes are assigned to you yet.</p>
      )}

      {offerings.data && offerings.data.length > 0 && (
        <>
          <div className="flex flex-wrap items-center gap-3">
            <label className="text-sm text-slate-600">Class</label>
            <select
              value={current ?? ''}
              onChange={(e) => setPicked(Number(e.target.value))}
              className="min-w-72 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              {offerings.data.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.course_code} · {o.course_name} ({o.department})
                </option>
              ))}
            </select>
          </div>

          <div className="flex gap-2 border-b">
            {TABS.map((t) => (
              <button
                key={t.key}
                onClick={() => setTab(t.key)}
                className={`-mb-px border-b-2 px-4 py-2 text-sm ${
                  tab === t.key ? 'border-indigo-600 font-medium text-indigo-600' : 'border-transparent text-slate-500 hover:text-slate-800'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          {current && tab === 'marks' && <MarksEntry key={current} offeringId={current} />}
          {current && tab === 'attendance' && <AttendanceEntry key={current} offeringId={current} />}
          {current && tab === 'upload' && <BulkUpload key={current} offeringId={current} />}
        </>
      )}

      <div className="overflow-x-auto rounded-xl bg-white shadow-sm">
        <div className="border-b px-4 py-3 font-semibold text-slate-900">Recent data entries</div>
        {history.data && history.data.length === 0 && <p className="p-4 text-sm text-slate-500">Nothing yet.</p>}
        {history.data && history.data.length > 0 && (
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-2">When</th><th className="px-4 py-2">By</th><th className="px-4 py-2">Class</th>
                <th className="px-4 py-2">Type</th><th className="px-4 py-2">Source</th><th className="px-4 py-2">Rows</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {history.data.map((j) => (
                <tr key={j.id}>
                  <td className="px-4 py-2 text-slate-500">{new Date(j.created_at).toLocaleString()}</td>
                  <td className="px-4 py-2">{j.user_name}</td>
                  <td className="px-4 py-2">{j.label}</td>
                  <td className="px-4 py-2 capitalize">{j.kind}</td>
                  <td className="px-4 py-2">{j.source === 'file' ? j.filename ?? 'file' : 'manual'}</td>
                  <td className="px-4 py-2">
                    {j.imported_rows}/{j.total_rows}
                    {j.error_rows > 0 && <span className="ml-1 text-red-600">({j.error_rows} skipped)</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}