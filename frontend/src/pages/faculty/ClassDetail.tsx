import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { api } from '../../lib/api'
import { pct } from '../../lib/format'
import type { ClassDetailResponse, Risk } from '../../lib/types'
import RiskBadge from '../../components/RiskBadge'

const FILTERS: (Risk | 'all')[] = ['all', 'high', 'medium', 'low']

export default function ClassDetail() {
  const { offeringId } = useParams()
  const [filter, setFilter] = useState<Risk | 'all'>('all')

  const { data, isLoading, error } = useQuery({
    queryKey: ['class', offeringId],
    queryFn: () => api<ClassDetailResponse>(`/api/offerings/${offeringId}/students`),
  })

  if (isLoading) return <p className="text-slate-500">Loading class...</p>
  if (error) return <p className="text-red-600">{(error as Error).message}</p>
  if (!data) return null

  const { offering, students } = data
  const shown = students.filter((s) => filter === 'all' || s.risk_level === filter)
  const count = (r: Risk) => students.filter((s) => s.risk_level === r).length

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <Link to="/classes" className="inline-flex items-center gap-1 text-sm text-indigo-600 hover:underline">
        <ArrowLeft className="h-4 w-4" /> Back to classes
      </Link>

      <div>
        <h1 className="text-2xl font-bold text-slate-900">{offering.course_name}</h1>
        <p className="text-slate-500">
          {offering.course_code} · {offering.department} · Semester {offering.semester} · {offering.academic_year}
        </p>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          ['Students', students.length, 'text-slate-900'],
          ['High risk', count('high'), 'text-red-600'],
          ['Medium risk', count('medium'), 'text-amber-600'],
          ['Low risk', count('low'), 'text-green-600'],
        ].map(([label, value, color]) => (
          <div key={label as string} className="rounded-xl bg-white p-4 shadow-sm">
            <div className="text-xs uppercase text-slate-400">{label}</div>
            <div className={`text-2xl font-bold ${color}`}>{value}</div>
          </div>
        ))}
      </div>

      <div className="flex gap-2">
        {FILTERS.map((f) => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            className={`rounded-full px-3 py-1 text-sm capitalize ${
              filter === f ? 'bg-indigo-600 text-white' : 'bg-white text-slate-600 hover:bg-slate-50'
            }`}
          >
            {f}
          </button>
        ))}
      </div>

      <div className="overflow-x-auto rounded-xl bg-white shadow-sm">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Roll no</th>
              <th className="px-4 py-3">Name</th>
              <th className="px-4 py-3">This subject avg</th>
              <th className="px-4 py-3">This subject att.</th>
              <th className="px-4 py-3">Overall avg</th>
              <th className="px-4 py-3">Overall att.</th>
              <th className="px-4 py-3">Risk</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {shown.map((s) => (
              <tr key={s.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-mono text-xs">{s.roll_no}</td>
                <td className="px-4 py-3">
                  <Link to={`/students/${s.id}`} className="font-medium text-indigo-600 hover:underline">
                    {s.full_name}
                  </Link>
                </td>
                <td className="px-4 py-3">{pct(s.subject_avg_pct)}</td>
                <td className="px-4 py-3">{pct(s.subject_attendance_pct)}</td>
                <td className="px-4 py-3">{pct(s.avg_pct)}</td>
                <td className={`px-4 py-3 ${(s.attendance_pct ?? 100) < 75 ? 'font-medium text-red-600' : ''}`}>
                  {pct(s.attendance_pct)}
                </td>
                <td className="px-4 py-3"><RiskBadge level={s.risk_level} /></td>
              </tr>
            ))}
          </tbody>
        </table>
        {shown.length === 0 && <p className="p-6 text-center text-slate-500">No students in this filter.</p>}
      </div>
    </div>
  )
}