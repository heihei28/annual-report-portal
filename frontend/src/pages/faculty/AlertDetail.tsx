import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { api } from '../../lib/api'
import { pct } from '../../lib/format'
import type { AlertDetailResponse } from '../../lib/types'
import RiskBadge from '../../components/RiskBadge'
import { useAuth } from '../../store/auth'
import AiPanel from '../../components/AiPanel'
import { AlertAiView } from '../../components/AiViews'
import type { AlertAi } from '../../lib/aiTypes'

const OPTIONS = [
  { key: 'notify_student', label: 'Notify student' },
  { key: 'notify_parent', label: 'Notify parent' },
  { key: 'schedule_meeting', label: 'Schedule a meeting' },
  { key: 'escalate', label: 'Escalate to HoD' },
  { key: 'resolve', label: 'Mark resolved' },
  { key: 'dismiss', label: 'Dismiss (false alarm)' },
]

const ACTION_LABEL: Record<string, string> = {
  notify_student: 'Notified student',
  notify_parent: 'Notified parent',
  schedule_meeting: 'Scheduled meeting',
  escalate: 'Escalated to HoD',
  resolve: 'Marked resolved',
  dismiss: 'Dismissed',
  auto_resolved: 'Auto-resolved by scan',
}

export const MEETING_LABEL: Record<string, string> = {
  pending: 'Waiting for reply',
  accepted: 'Accepted',
  reschedule_requested: 'Asked for another time',
  completed: 'Completed',
  cancelled: 'Cancelled',
}

export default function AlertDetail() {
  const { alertId } = useParams()
  const { profile } = useAuth()
  const qc = useQueryClient()

  const [sel, setSel] = useState<Set<string>>(new Set())
  const [note, setNote] = useState('')
  const [when, setWhen] = useState('')
  const [location, setLocation] = useState('Faculty cabin')
  const [agenda, setAgenda] = useState('')
  const [result, setResult] = useState<{ done: string[]; skipped: string[] } | null>(null)

  const { data, isLoading, error } = useQuery({
    queryKey: ['alert', alertId],
    queryFn: () => api<AlertDetailResponse>(`/api/alerts/${alertId}`),
  })

  const act = useMutation({
    mutationFn: () =>
      api<{ done: string[]; skipped: string[] }>(`/api/alerts/${alertId}/actions`, {
        method: 'POST',
        body: JSON.stringify({
          actions: [...sel],
          note: note.trim() || null,
          meeting: sel.has('schedule_meeting')
            ? { scheduled_at: new Date(when).toISOString(), location, agenda: agenda.trim() || null }
            : null,
        }),
      }),
    onSuccess: (r) => {
      setResult(r)
      setSel(new Set())
      setNote('')
      setWhen('')
      setAgenda('')
      void qc.invalidateQueries({ queryKey: ['alert', alertId] })
      void qc.invalidateQueries({ queryKey: ['alerts'] })
    },
  })

  const complete = useMutation({
    mutationFn: (id: number) => api(`/api/meetings/${id}/complete`, { method: 'PATCH' }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['alert', alertId] }),
  })

  const addTask = useMutation({
    mutationFn: () =>
      api('/api/kanban/quick-task', {
        method: 'POST',
        body: JSON.stringify({
          title: `Follow up: ${a.student_name} (${a.roll_no})`,
          link: `/alerts/${a.id}`, source: 'alert', description: a.reasons[0] ?? null,
        }),
      }),
  })

  if (isLoading) return <p className="text-slate-500">Loading alert...</p>
  if (error) return <p className="text-red-600">{(error as Error).message}</p>
  if (!data) return null

  const { alert: a, actions, meetings, has_parent } = data
  const closed = a.status === 'resolved' || a.status === 'dismissed'

  const toggle = (key: string) => {
    const next = new Set(sel)
    if (next.has(key)) next.delete(key)
    else {
      next.add(key)
      if (key === 'resolve') next.delete('dismiss')
      if (key === 'dismiss') next.delete('resolve')
    }
    setSel(next)
  }

  const canSubmit = sel.size > 0 && !act.isPending && (!sel.has('schedule_meeting') || when !== '')
  const options = OPTIONS.filter((o) => o.key !== 'escalate' || profile?.role === 'faculty')

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <Link to="/alerts" className="inline-flex items-center gap-1 text-sm text-indigo-600 hover:underline">
        <ArrowLeft className="h-4 w-4" /> Back to alerts
      </Link>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-white p-6 shadow-sm">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">{a.student_name}</h1>
          <p className="text-slate-500">
            {a.roll_no} · Year {a.year} · Advisor: {a.assigned_name ?? 'Not assigned'}
          </p>
          <Link to={`/students/${a.student_id}`} className="text-sm text-indigo-600 hover:underline">
            View full student profile
          </Link>
          {' · '}
          <button onClick={() => addTask.mutate()} disabled={addTask.isPending}
            className="text-sm text-indigo-600 hover:underline disabled:opacity-50">
            {addTask.isSuccess ? 'Added to my tasks' : addTask.isPending ? 'Adding...' : '+ Add to my tasks'}
          </button>
        </div>
        <div className="text-right">
          <RiskBadge level={a.severity} />
          <div className="mt-1 text-xs capitalize text-slate-500">
            Status: {a.status}
            {a.escalated ? ' · escalated' : ''}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {[
          ['Attendance', pct(a.metrics.attendance_pct)],
          ['Average marks', pct(a.metrics.avg_pct)],
          ['Failing subjects', String(a.metrics.failing_subjects)],
          ['Marks trend', `${a.metrics.trend} pts`],
        ].map(([l, v]) => (
          <div key={l} className="rounded-xl bg-white p-4 shadow-sm">
            <div className="text-xs uppercase text-slate-400">{l}</div>
            <div className="text-2xl font-bold text-slate-900">{v}</div>
          </div>
        ))}
      </div>

      <div className="rounded-xl border border-amber-200 bg-amber-50 p-4">
        <h2 className="font-semibold text-amber-900">Why flagged</h2>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-amber-900">
          {a.reasons.map((r) => <li key={r}>{r}</li>)}
        </ul>
      </div>
      <AiPanel<AlertAi>
        key={a.id}
        title="AI explanation and suggestions"
        hint="Possible factors, interventions and draft messages you can edit"
        path="/api/ai/alert"
        body={{ alert_id: a.id }}
        render={(d) => <AlertAiView data={d} onUse={(t) => setNote(t)} />}
      />

      {!closed && (
        <div className="rounded-xl bg-white p-6 shadow-sm">
          <h2 className="font-semibold text-slate-900">Take action</h2>
          <p className="text-sm text-slate-500">Nothing is sent until you press the button.</p>

          <div className="mt-4 grid gap-2 sm:grid-cols-2">
            {options.map((o) => (
              <label key={o.key} className="flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-2 text-sm hover:bg-slate-50">
                <input type="checkbox" checked={sel.has(o.key)} onChange={() => toggle(o.key)} />
                {o.label}
                {o.key === 'notify_parent' && !has_parent && (
                  <span className="text-xs text-slate-400">(no parent linked)</span>
                )}
              </label>
            ))}
          </div>

          {sel.has('schedule_meeting') && (
            <div className="mt-4 grid gap-3 sm:grid-cols-3">
              <input
                type="datetime-local"
                value={when}
                onChange={(e) => setWhen(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                placeholder="Location"
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                value={agenda}
                onChange={(e) => setAgenda(e.target.value)}
                placeholder="Agenda (optional)"
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          )}

          <textarea
            value={note}
            onChange={(e) => setNote(e.target.value)}
            rows={3}
            placeholder="Message to include (optional). A default message is used if empty."
            className="mt-4 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />

          <button
            onClick={() => act.mutate()}
            disabled={!canSubmit}
            className="mt-3 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {act.isPending ? 'Sending...' : 'Confirm and send'}
          </button>
          {act.error && <p className="mt-2 text-sm text-red-600">{(act.error as Error).message}</p>}
          {result && (
            <div className="mt-3 rounded-lg bg-green-50 p-3 text-sm text-green-800">
              {result.done.join(' · ')}
              {result.skipped.length > 0 && (
                <div className="mt-1 text-amber-700">Skipped: {result.skipped.join('; ')}</div>
              )}
            </div>
          )}
        </div>
      )}

      {meetings.length > 0 && (
        <div className="rounded-xl bg-white p-6 shadow-sm">
          <h2 className="font-semibold text-slate-900">Meetings</h2>
          <div className="mt-3 space-y-2">
            {meetings.map((m) => (
              <div key={m.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border p-3 text-sm">
                <div>
                  <div className="font-medium">{new Date(m.scheduled_at).toLocaleString()}</div>
                  <div className="text-slate-500">{m.location}</div>
                  {m.response_note && <div className="text-xs text-slate-500">Reply: {m.response_note}</div>}
                </div>
                <div className="flex items-center gap-3">
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs">{MEETING_LABEL[m.status]}</span>
                  {(m.status === 'pending' || m.status === 'accepted') && (
                    <button
                      onClick={() => complete.mutate(m.id)}
                      className="text-xs text-indigo-600 hover:underline"
                    >
                      Mark completed
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
          <p className="mt-2 text-xs text-slate-400">
            If a student asks for another time, schedule a new meeting from the panel above.
          </p>
        </div>
      )}

      <div className="rounded-xl bg-white p-6 shadow-sm">
        <h2 className="font-semibold text-slate-900">History</h2>
        {actions.length === 0 && <p className="mt-2 text-sm text-slate-500">No actions yet.</p>}
        <ul className="mt-3 space-y-2 text-sm">
          {actions.map((x) => (
            <li key={x.id} className="flex justify-between border-b pb-2">
              <span>
                {ACTION_LABEL[x.action_type] ?? x.action_type}
                {x.actor_name ? ` by ${x.actor_name}` : ''}
                {x.notes ? ` — "${x.notes}"` : ''}
              </span>
              <span className="text-xs text-slate-400">{new Date(x.created_at).toLocaleString()}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  )
}