import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { RefreshCw } from 'lucide-react'
import { api } from '../../lib/api'
import type { AlertItem } from '../../lib/types'
import RiskBadge from '../../components/RiskBadge'
import { useAuth } from '../../store/auth'

type StatusTab = 'active' | 'resolved' | 'dismissed'

interface ScanResult {
  scanned: number
  created: number
  updated: number
  resolved: number
}

export default function Alerts() {
  const { profile } = useAuth()
  const qc = useQueryClient()
  const [status, setStatus] = useState<StatusTab>('active')
  const [scope, setScope] = useState<'mine' | 'dept'>('mine')

  const { data, isLoading, error } = useQuery({
    queryKey: ['alerts', status, scope],
    queryFn: () => api<AlertItem[]>(`/api/alerts?status=${status}&scope=${scope}`),
  })

  const scan = useMutation({
    mutationFn: () => api<ScanResult>('/api/alerts/scan', { method: 'POST' }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['alerts'] }),
  })

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Student Alerts</h1>
          <p className="text-slate-500">Students flagged by the risk engine. Open one to take action.</p>
        </div>
        <button
          onClick={() => scan.mutate()}
          disabled={scan.isPending}
          className="flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
        >
          <RefreshCw className={`h-4 w-4 ${scan.isPending ? 'animate-spin' : ''}`} />
          {scan.isPending ? 'Scanning...' : 'Run scan'}
        </button>
      </div>

      {scan.data && (
        <div className="rounded-lg bg-green-50 p-3 text-sm text-green-800">
          Scanned {scan.data.scanned} students: {scan.data.created} new, {scan.data.updated} updated,{' '}
          {scan.data.resolved} auto-resolved.
        </div>
      )}
      {scan.error && <p className="text-red-600">{(scan.error as Error).message}</p>}

      <div className="flex flex-wrap items-center gap-2">
        {(['active', 'resolved', 'dismissed'] as StatusTab[]).map((s) => (
          <button
            key={s}
            onClick={() => setStatus(s)}
            className={`rounded-full px-3 py-1 text-sm capitalize ${
              status === s ? 'bg-indigo-600 text-white' : 'bg-white text-slate-600 hover:bg-slate-50'
            }`}
          >
            {s}
          </button>
        ))}
        {profile?.role === 'faculty' && (
          <select
            value={scope}
            onChange={(e) => setScope(e.target.value as 'mine' | 'dept')}
            className="ml-auto rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
          >
            <option value="mine">My advisees</option>
            <option value="dept">Whole department</option>
          </select>
        )}
      </div>

      {isLoading && <p className="text-slate-500">Loading alerts...</p>}
      {error && <p className="text-red-600">{(error as Error).message}</p>}
      {data && data.length === 0 && (
        <p className="rounded-xl bg-white p-6 text-center text-slate-500">
          No alerts here. Click "Run scan" to generate them.
        </p>
      )}

      {data && data.length > 0 && (
        <div className="overflow-x-auto rounded-xl bg-white shadow-sm">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Severity</th>
                <th className="px-4 py-3">Student</th>
                <th className="px-4 py-3">Main reason</th>
                <th className="px-4 py-3">Advisor</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {data.map((a) => (
                <tr key={a.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3"><RiskBadge level={a.severity} /></td>
                  <td className="px-4 py-3">
                    <Link to={`/alerts/${a.id}`} className="font-medium text-indigo-600 hover:underline">
                      {a.student_name}
                    </Link>
                    <div className="font-mono text-xs text-slate-400">{a.roll_no}</div>
                  </td>
                  <td className="px-4 py-3 text-slate-600">{a.reasons[0] ?? '—'}</td>
                  <td className="px-4 py-3 text-slate-600">{a.assigned_name ?? '—'}</td>
                  <td className="px-4 py-3 capitalize">
                    {a.status}
                    {a.escalated && (
                      <span className="ml-2 rounded bg-red-50 px-1.5 py-0.5 text-xs text-red-700">escalated</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}