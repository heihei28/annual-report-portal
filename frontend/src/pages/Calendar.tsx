import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import FullCalendar from '@fullcalendar/react'
import dayGridPlugin from '@fullcalendar/daygrid'
import timeGridPlugin from '@fullcalendar/timegrid'
import listPlugin from '@fullcalendar/list'
import interactionPlugin from '@fullcalendar/interaction'
import type { DatesSetArg, EventClickArg } from '@fullcalendar/core'
import { api } from '../lib/api'
import { useAuth } from '../store/auth'

type NoteType = 'meeting' | 'event' | 'exam' | 'deadline' | 'holiday' | 'other' | 'roadmap'

interface CalItem {
  id: string
  type: NoteType
  title: string
  date: string
  end_date?: string | null
  time?: string
  link?: string | null
}

const COLORS: Record<NoteType, string> = {
  meeting: '#4f46e5', event: '#0ea5e9', exam: '#dc2626',
  deadline: '#d97706', holiday: '#16a34a', other: '#94a3b8', roadmap: '#8b5cf6',
}

function NoteForm({ onCreated }: { onCreated: () => void }) {
  const [f, setF] = useState({ title: '', note_type: 'exam', start_date: '', end_date: '', description: '' })
  const create = useMutation({
    mutationFn: () =>
      api('/api/calendar/notes', {
        method: 'POST',
        body: JSON.stringify({ ...f, end_date: f.end_date || null, description: f.description || null }),
      }),
    onSuccess: () => {
      setF({ title: '', note_type: 'exam', start_date: '', end_date: '', description: '' })
      onCreated()
    },
  })
  const input = 'rounded-lg border border-slate-300 px-3 py-2 text-sm'
  return (
    <div className="rounded-xl bg-white p-4 shadow-sm">
      <h3 className="font-semibold text-slate-900">Add exam / deadline / note</h3>
      <div className="mt-3 grid gap-3 sm:grid-cols-5">
        <input placeholder="Title" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} className={input} />
        <select value={f.note_type} onChange={(e) => setF({ ...f, note_type: e.target.value })} className={input}>
          {['exam', 'deadline', 'holiday', 'other'].map((t) => <option key={t} value={t}>{t}</option>)}
        </select>
        <input type="date" value={f.start_date} onChange={(e) => setF({ ...f, start_date: e.target.value })} className={input} />
        <input type="date" value={f.end_date} onChange={(e) => setF({ ...f, end_date: e.target.value })} className={input} placeholder="End (optional)" />
        <input placeholder="Description (optional)" value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} className={input} />
      </div>
      <button
        onClick={() => create.mutate()}
        disabled={!f.title.trim() || !f.start_date || create.isPending}
        className="mt-3 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
      >
        {create.isPending ? 'Adding...' : 'Add to calendar'}
      </button>
      {create.error && <p className="mt-2 text-sm text-red-600">{(create.error as Error).message}</p>}
    </div>
  )
}

export default function CalendarPage() {
  const { profile } = useAuth()
  const nav = useNavigate()
  const qc = useQueryClient()
  const [range, setRange] = useState<{ start: string; end: string } | null>(null)
  const canManage = profile?.role === 'hod' || profile?.role === 'admin'

  const { data, isLoading, error } = useQuery({
    queryKey: ['calendar', range?.start, range?.end],
    queryFn: () => api<CalItem[]>(`/api/calendar?start=${range!.start}&end=${range!.end}`),
    enabled: !!range,
  })

  const events = (data ?? []).map((it) => ({
    id: it.id,
    title: it.time ? `${it.time} · ${it.title}` : it.title,
    start: it.date,
    end: it.end_date ?? undefined,
    allDay: it.type !== 'meeting',
    backgroundColor: COLORS[it.type],
    borderColor: COLORS[it.type],
    extendedProps: { link: it.link },
  }))

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Calendar</h1>
        <p className="text-slate-500">Meetings, department events, exams and deadlines.</p>
      </div>

      <div className="flex flex-wrap gap-3 text-xs text-slate-500">
        {Object.entries(COLORS).map(([k, c]) => (
          <span key={k} className="flex items-center gap-1.5 capitalize">
            <span className="h-2.5 w-2.5 rounded-full" style={{ background: c }} /> {k}
          </span>
        ))}
      </div>

      {error && <p className="text-red-600">{(error as Error).message}</p>}
      {isLoading && <p className="text-slate-500">Loading...</p>}

      <div className="rounded-xl bg-white p-3 shadow-sm">
        <FullCalendar
          plugins={[dayGridPlugin, timeGridPlugin, listPlugin, interactionPlugin]}
          initialView="dayGridMonth"
          headerToolbar={{ left: 'prev,next today', center: 'title', right: 'dayGridMonth,timeGridWeek,listWeek' }}
          height="auto"
          events={events}
          eventClick={(arg: EventClickArg) => {
            const link = arg.event.extendedProps.link as string | null
            if (link) nav(link)
          }}
          datesSet={(arg: DatesSetArg) =>
            setRange({ start: arg.startStr.slice(0, 10), end: arg.endStr.slice(0, 10) })
          }
        />
      </div>

      {canManage && <NoteForm onCreated={() => void qc.invalidateQueries({ queryKey: ['calendar'] })} />}
    </div>
  )
}