import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../../lib/api'
import type { ReportMeta, ReportRow } from '../../lib/reportTypes'
import StatusBadge from '../../components/StatusBadge'

export default function Reports() {
  const nav = useNavigate()
  const qc = useQueryClient()
  const meta = useQuery({ queryKey: ['report-meta'], queryFn: () => api<ReportMeta>('/api/reports/meta') })
  const list = useQuery({ queryKey: ['reports'], queryFn: () => api<ReportRow[]>('/api/reports') })

  const [dept, setDept] = useState('')
  const [year, setYear] = useState('')
  const [template, setTemplate] = useState('')
  const [title, setTitle] = useState('')

  const m = meta.data
  const isAdmin = (m?.departments.length ?? 0) > 0

  const create = useMutation({
    mutationFn: () =>
      api<{ id: number }>('/api/reports', {
        method: 'POST',
        body: JSON.stringify({
          academic_year: year || m?.years[0],
          template: template || m?.templates[0].key,
          department: isAdmin ? dept || m?.departments[0] : null,
          title: title.trim() || null,
        }),
      }),
    onSuccess: (r) => {
      void qc.invalidateQueries({ queryKey: ['reports'] })
      nav(`/reports/${r.id}`)
    },
  })

  const input = 'rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm'

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Annual Reports</h1>
        <p className="text-slate-500">Create a report from a template. The data fills in automatically.</p>
      </div>

      {m && (
        <div className="rounded-xl bg-white p-5 shadow-sm">
          <h2 className="font-semibold text-slate-900">New report</h2>
          <div className="mt-3 grid gap-3 sm:grid-cols-4">
            {isAdmin && (
              <select value={dept || m.departments[0]} onChange={(e) => setDept(e.target.value)} className={input}>
                {m.departments.map((d) => <option key={d}>{d}</option>)}
              </select>
            )}
            <select value={year || m.years[0]} onChange={(e) => setYear(e.target.value)} className={input}>
              {m.years.map((y) => <option key={y}>{y}</option>)}
            </select>
            <select value={template || m.templates[0].key} onChange={(e) => setTemplate(e.target.value)} className={input}>
              {m.templates.map((t) => <option key={t.key} value={t.key}>{t.label}</option>)}
            </select>
            <input placeholder="Title (optional)" value={title} onChange={(e) => setTitle(e.target.value)} className={input} />
          </div>
          <p className="mt-2 text-xs text-slate-500">
            Sections: {m.templates.find((t) => t.key === (template || m.templates[0].key))?.sections.join(', ')}
          </p>
          <button
            onClick={() => create.mutate()}
            disabled={create.isPending}
            className="mt-3 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {create.isPending ? 'Creating...' : 'Create report'}
          </button>
          {create.error && <p className="mt-2 text-sm text-red-600">{(create.error as Error).message}</p>}
        </div>
      )}

      {list.isLoading && <p className="text-slate-500">Loading...</p>}
      {list.error && <p className="text-red-600">{(list.error as Error).message}</p>}
      {list.data && list.data.length === 0 && (
        <p className="rounded-xl bg-white p-6 text-center text-slate-500">No reports yet.</p>
      )}

      {list.data && list.data.length > 0 && (
        <div className="overflow-x-auto rounded-xl bg-white shadow-sm">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Report</th><th className="px-4 py-3">Department</th>
                <th className="px-4 py-3">Year</th><th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Updated</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {list.data.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3">
                    <Link to={`/reports/${r.id}`} className="font-medium text-indigo-600 hover:underline">{r.title}</Link>
                  </td>
                  <td className="px-4 py-3">{r.department.code}</td>
                  <td className="px-4 py-3">{r.academic_year}</td>
                  <td className="px-4 py-3"><StatusBadge status={r.status} /></td>
                  <td className="px-4 py-3 text-slate-500">{new Date(r.updated_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}