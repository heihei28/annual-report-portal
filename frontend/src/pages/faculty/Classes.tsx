import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Users } from 'lucide-react'
import { api } from '../../lib/api'
import type { OfferingSummary } from '../../lib/types'

export default function Classes() {
  const [search, setSearch] = useState('')
  const { data, isLoading, error } = useQuery({
    queryKey: ['offerings'],
    queryFn: () => api<OfferingSummary[]>('/api/faculty/offerings'),
  })

  const list = (data ?? []).filter((o) =>
    `${o.course_code} ${o.course_name} ${o.department}`.toLowerCase().includes(search.toLowerCase()),
  )

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Classes</h1>
          <p className="text-slate-500">Select a class to see its students and risk levels.</p>
        </div>
        <input
          placeholder="Search course or code..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="w-64 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-500"
        />
      </div>

      {isLoading && <p className="text-slate-500">Loading classes...</p>}
      {error && <p className="text-red-600">{(error as Error).message}</p>}
      {data && list.length === 0 && <p className="text-slate-500">No classes found.</p>}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {list.map((o) => (
          <Link
            key={o.id}
            to={`/classes/${o.id}`}
            className="rounded-xl bg-white p-5 shadow-sm ring-1 ring-transparent transition hover:ring-indigo-400"
          >
            <div className="flex items-center justify-between text-xs">
              <span className="rounded bg-indigo-50 px-2 py-0.5 font-medium text-indigo-700">
                {o.course_code}
              </span>
              <span className="text-slate-400">{o.department} · Sem {o.semester}</span>
            </div>
            <h3 className="mt-3 font-semibold text-slate-900">{o.course_name}</h3>
            <div className="mt-3 flex items-center gap-1.5 text-sm text-slate-500">
              <Users className="h-4 w-4" />
              {o.enrolled} students · Section {o.section}
            </div>
          </Link>
        ))}
      </div>
    </div>
  )
}