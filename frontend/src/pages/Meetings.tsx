import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../lib/api'
import type { Meeting } from '../lib/types'
import { useAuth } from '../store/auth'
import { MEETING_LABEL } from './faculty/AlertDetail'

export default function Meetings() {
  const { profile } = useAuth()
  const qc = useQueryClient()
  const isStaff = profile?.role === 'faculty' || profile?.role === 'hod' || profile?.role === 'admin'

  const { data, isLoading, error } = useQuery({
    queryKey: ['meetings'],
    queryFn: () => api<Meeting[]>('/api/meetings'),
  })

  const respond = useMutation({
    mutationFn: (v: { id: number; response: 'accept' | 'reschedule'; note: string | null }) =>
      api(`/api/meetings/${v.id}/respond`, {
        method: 'PATCH',
        body: JSON.stringify({ response: v.response, note: v.note }),
      }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['meetings'] }),
  })

  const complete = useMutation({
    mutationFn: (id: number) => api(`/api/meetings/${id}/complete`, { method: 'PATCH' }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['meetings'] }),
  })

  const askAnotherTime = (id: number) => {
    const note = window.prompt('Why do you need another time? (optional)')
    if (note === null) return
    respond.mutate({ id, response: 'reschedule', note: note.trim() || null })
  }

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Meetings</h1>
        <p className="text-slate-500">
          {isStaff ? 'Meetings you have scheduled.' : 'Meeting requests from your faculty advisor.'}
        </p>
      </div>

      {isLoading && <p className="text-slate-500">Loading...</p>}
      {error && <p className="text-red-600">{(error as Error).message}</p>}
      {data && data.length === 0 && (
        <p className="rounded-xl bg-white p-6 text-center text-slate-500">No meetings yet.</p>
      )}
      {respond.error && <p className="text-red-600">{(respond.error as Error).message}</p>}

      {data?.map((m) => (
        <div key={m.id} className="rounded-xl bg-white p-5 shadow-sm">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <div className="font-semibold text-slate-900">{new Date(m.scheduled_at).toLocaleString()}</div>
              <div className="text-sm text-slate-500">
                {m.location} · {isStaff ? `Student: ${m.student_name}` : `With: ${m.organizer_name}`}
              </div>
              {m.agenda && <div className="mt-2 text-sm text-slate-700">{m.agenda}</div>}
              {m.response_note && <div className="mt-1 text-xs text-slate-500">Reply: {m.response_note}</div>}
            </div>
            <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs">{MEETING_LABEL[m.status]}</span>
          </div>

          {!isStaff && (m.status === 'pending' || m.status === 'accepted') && (
            <div className="mt-3 flex gap-2">
              {m.status === 'pending' && (
                <button
                  onClick={() => respond.mutate({ id: m.id, response: 'accept', note: null })}
                  className="rounded-lg bg-green-600 px-3 py-1.5 text-sm text-white hover:bg-green-700"
                >
                  Accept
                </button>
              )}
              <button
                onClick={() => askAnotherTime(m.id)}
                className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-50"
              >
                Ask for another time
              </button>
            </div>
          )}

          {isStaff && (m.status === 'pending' || m.status === 'accepted') && (
            <button
              onClick={() => complete.mutate(m.id)}
              className="mt-3 text-sm text-indigo-600 hover:underline"
            >
              Mark completed
            </button>
          )}
        </div>
      ))}
    </div>
  )
}