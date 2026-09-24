import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '../../lib/api'
import type { Child } from '../../lib/dashTypes'
import StudentCharts from '../../components/StudentCharts'
import { useAuth } from '../../store/auth'

export default function StudentDashboard() {
  const { profile } = useAuth()
  const isParent = profile?.role === 'parent'
  const [picked, setPicked] = useState<string>()

  const kids = useQuery({
    queryKey: ['children'],
    queryFn: () => api<Child[]>('/api/dashboard/children'),
    enabled: isParent,
  })

  if (!isParent) {
    return (
      <div className="mx-auto max-w-6xl">
        <StudentCharts />
      </div>
    )
  }

  if (kids.isLoading) return <p className="text-slate-500">Loading...</p>
  if (kids.error) return <p className="text-red-600">{(kids.error as Error).message}</p>
  if (!kids.data || kids.data.length === 0) {
    return <p className="rounded-xl bg-white p-6 text-slate-500">No student is linked to this account.</p>
  }

  const current = picked ?? kids.data[0].id
  return (
    <div className="mx-auto max-w-6xl space-y-4">
      {kids.data.length > 1 && (
        <select
          value={current}
          onChange={(e) => setPicked(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          {kids.data.map((c) => (
            <option key={c.id} value={c.id}>{c.name} ({c.roll_no})</option>
          ))}
        </select>
      )}
      <StudentCharts studentId={current} />
    </div>
  )
}