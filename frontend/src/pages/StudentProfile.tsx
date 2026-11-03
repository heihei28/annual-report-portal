import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { api } from '../lib/api'
import { pct } from '../lib/format'
import type { StudentProfileResponse } from '../lib/types'
import RiskBadge from '../components/RiskBadge'
import StudentCharts from '../components/StudentCharts'

export default function StudentProfile() {
  const { studentId } = useParams()
  const navigate = useNavigate()
  const { data, isLoading, error } = useQuery({
    queryKey: ['student', studentId],
    queryFn: () => api<StudentProfileResponse>(`/api/students/${studentId}`),
  })

  if (isLoading) return <p className="text-slate-500">Loading student...</p>
  if (error) return <p className="text-red-600">{(error as Error).message}</p>
  if (!data) return null

  const { summary: s } = data
  const trendText = s.trend > 0 ? `+${s.trend}` : `${s.trend}`

  const stats = [
    { label: 'Attendance', value: pct(s.attendance_pct), bad: (s.attendance_pct ?? 100) < 75 },
    { label: 'Average marks', value: pct(s.avg_pct), bad: (s.avg_pct ?? 100) < 50 },
    { label: 'Failing subjects', value: String(s.failing_subjects), bad: s.failing_subjects > 0 },
    { label: 'Marks trend', value: `${trendText} pts`, bad: s.trend <= -8 },
  ]

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <button
        onClick={() => navigate(-1)}
        className="inline-flex items-center gap-1 text-sm text-indigo-600 hover:underline"
      >
        <ArrowLeft className="h-4 w-4" /> Back
      </button>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-white p-6 shadow-sm">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">{data.full_name}</h1>
          <p className="text-slate-500">
            {data.roll_no} · {data.department.code} · Year {data.year} · Section {data.section}
            {data.batch ? ` · Batch ${data.batch}` : ''}
          </p>
          <p className="text-sm text-slate-500">Advisor: {data.advisor ?? 'Not assigned'}</p>
          <Link to={`/students/${data.id}/skills`} className="text-sm text-indigo-600 hover:underline">
            View skill profile and job-role readiness
          </Link>
           <Link to={`/students/${data.id}/roadmap`} className="block text-sm text-indigo-600 hover:underline">
            View learning roadmap
          </Link>
        </div>
        <div className="text-right">
          <div className="mb-1 text-xs uppercase text-slate-400">Risk level</div>
          <RiskBadge level={s.risk_level} />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {stats.map((x) => (
          <div key={x.label} className="rounded-xl bg-white p-4 shadow-sm">
            <div className="text-xs uppercase text-slate-400">{x.label}</div>
            <div className={`text-2xl font-bold ${x.bad ? 'text-red-600' : 'text-slate-900'}`}>{x.value}</div>
          </div>
        ))}
      </div>

      {s.reasons.length > 0 && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4">
          <h2 className="font-semibold text-amber-900">Why this student is flagged</h2>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-amber-900">
            {s.reasons.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="overflow-x-auto rounded-xl bg-white shadow-sm">
        <div className="border-b px-4 py-3 font-semibold text-slate-900">Subject-wise performance</div>
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Subject</th>
              <th className="px-4 py-3">Attendance</th>
              <th className="px-4 py-3">Average</th>
              <th className="px-4 py-3">Assessments</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {data.subjects.map((sub) => (
              <tr key={sub.offering_id}>
                <td className="px-4 py-3">
                  <div className="font-medium text-slate-900">{sub.name}</div>
                  <div className="text-xs text-slate-400">{sub.code}</div>
                </td>
                <td className="px-4 py-3">
                  <div className={(sub.attendance_pct ?? 100) < 75 ? 'font-medium text-red-600' : ''}>
                    {pct(sub.attendance_pct)}
                  </div>
                  <div className="mt-1 h-1.5 w-24 rounded bg-slate-100">
                    <div
                      className={`h-1.5 rounded ${(sub.attendance_pct ?? 100) < 75 ? 'bg-red-500' : 'bg-green-500'}`}
                      style={{ width: `${sub.attendance_pct ?? 0}%` }}
                    />
                  </div>
                </td>
                <td className={`px-4 py-3 ${(sub.avg_pct ?? 100) < 40 ? 'font-medium text-red-600' : ''}`}>
                  {pct(sub.avg_pct)}
                </td>
                <td className="px-4 py-3">
                  <div className="flex flex-wrap gap-1.5">
                    {sub.marks.map((m) => (
                      <span
                        key={m.type}
                        className={`rounded px-2 py-0.5 text-xs ${
                          m.pct < 40 ? 'bg-red-50 text-red-700' : 'bg-slate-100 text-slate-700'
                        }`}
                      >
                        {m.type}: {m.score}/{m.max}
                      </span>
                    ))}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <StudentCharts studentId={data.id} compact />
    </div>
  )
}