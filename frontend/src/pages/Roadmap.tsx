import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { api } from '../lib/api'
import type { RoleReadiness } from '../lib/competencyTypes'
import type { RoadmapItem, RoadmapResponse } from '../lib/roadmapTypes'
import Panel from '../components/Panel'
import { useAuth } from '../store/auth'

const KIND: Record<string, { label: string; cls: string }> = {
  practice: { label: 'Practice', cls: 'bg-indigo-100 text-indigo-700' },
  project: { label: 'Project', cls: 'bg-violet-100 text-violet-700' },
  peer_session: { label: 'Peer learning', cls: 'bg-sky-100 text-sky-700' },
  assessment: { label: 'Assessment', cls: 'bg-amber-100 text-amber-700' },
  checkpoint: { label: 'Checkpoint', cls: 'bg-green-100 text-green-700' },
}

const STATUS = [
  { v: 'todo', l: 'To do', on: 'bg-slate-700 text-white' },
  { v: 'in_progress', l: 'In progress', on: 'bg-amber-500 text-white' },
  { v: 'done', l: 'Done', on: 'bg-green-600 text-white' },
] as const

const weekRange = (start: string, w: number) => {
  const a = new Date(`${start}T00:00:00`)
  a.setDate(a.getDate() + 7 * (w - 1))
  const b = new Date(a)
  b.setDate(b.getDate() + 6)
  const f = (d: Date) => d.toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
  return `${f(a)} – ${f(b)}`
}

function ItemCard({ it, canEdit, busy, onStatus }: {
  it: RoadmapItem
  canEdit: boolean
  busy: boolean
  onStatus: (s: string) => void
}) {
  const r = it.rationale
  const done = it.status === 'done'
  return (
    <div className={`rounded-lg border p-3 ${it.kind === 'checkpoint' ? 'border-green-300 bg-green-50/40' : 'border-slate-200'} ${done ? 'opacity-60' : ''}`}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${KIND[it.kind].cls}`}>{KIND[it.kind].label}</span>
          <span className={`font-medium text-slate-900 ${done ? 'line-through' : ''}`}>{it.title}</span>
          <span className="text-xs text-slate-400">{it.hours} h · due {it.due_date}</span>
        </div>
        {canEdit && (
          <div className="flex gap-1">
            {STATUS.map((s) => (
              <button key={s.v} disabled={busy} onClick={() => onStatus(s.v)}
                className={`rounded px-2 py-1 text-xs ${it.status === s.v ? s.on : 'bg-slate-100 text-slate-600 hover:bg-slate-200'} disabled:opacity-50`}>
                {s.l}
              </button>
            ))}
          </div>
        )}
        {!canEdit && (
          <span className="rounded bg-slate-100 px-2 py-1 text-xs capitalize text-slate-600">{it.status.replace('_', ' ')}</span>
        )}
      </div>

      {it.description && <p className="mt-2 text-sm text-slate-600">{it.description}</p>}

      {it.kind === 'checkpoint' && (
        <ul className="mt-2 space-y-0.5 text-sm text-slate-700">
          {it.skills.map((s) => (
            <li key={s.code}>{s.name}: {s.baseline}% now → target {s.target}%</li>
          ))}
        </ul>
      )}
      {it.milestone && (
        <p className="mt-2 rounded bg-green-50 px-2 py-1 text-xs font-medium text-green-800">{it.milestone}</p>
      )}

      <details className="mt-2 text-sm">
        <summary className="cursor-pointer text-indigo-600">Why this?</summary>
        <div className="mt-2 space-y-1 rounded-lg bg-slate-50 p-3 text-xs text-slate-600">
          {r.why && <p>{r.why}</p>}
          {r.priority !== undefined && (
            <p>
              Priority {r.priority}/100
              {r.current !== undefined && ` · ${r.current}% → ${r.target}%`}
              {r.readiness_gain ? ` · +${r.readiness_gain} readiness points` : ''}
            </p>
          )}
          {r.unlocks && r.unlocks.length > 0 && <p>Unlocks: {r.unlocks.join(', ')}</p>}
          {r.blocked_by && r.blocked_by.length > 0 && <p>Needs first: {r.blocked_by.join(', ')}</p>}
          {r.covers && (
            <ul className="list-disc pl-4">
              {r.covers.map((c) => <li key={c.skill}>{c.skill}: about {c.hours} h of practice replaced</li>)}
            </ul>
          )}
          {!!r.hours_credited_to_projects && r.hours_credited_to_projects > 0 && (
            <p>{r.hours_credited_to_projects} h of this skill are covered by a project below.</p>
          )}
        </div>
      </details>
    </div>
  )
}

export default function Roadmap() {
  const { studentId } = useParams()
  const { profile } = useAuth()
  const qc = useQueryClient()
  const qs = studentId ? `?student_id=${studentId}` : ''
  const canEdit = profile?.role !== 'parent'
  const [roleCode, setRoleCode] = useState('')
  const [weekly, setWeekly] = useState(6)
  const [weeks, setWeeks] = useState(12)

  const rm = useQuery({
    queryKey: ['roadmap', studentId ?? 'me'],
    queryFn: () => api<RoadmapResponse>(`/api/roadmap${qs}`),
  })
  const roles = useQuery({
    queryKey: ['skills', 'readiness', studentId ?? 'me'],
    queryFn: () => api<RoleReadiness[]>(`/api/competency/readiness${qs}`),
  })

  const refresh = () => {
    void qc.invalidateQueries({ queryKey: ['roadmap'] })
    void qc.invalidateQueries({ queryKey: ['calendar'] })
  }

  const chosenRole = roleCode || rm.data?.roadmap?.role_code || roles.data?.[0]?.role_code || ''
  const gen = useMutation({
    mutationFn: () =>
      api<{ id: number }>('/api/roadmap/generate', {
        method: 'POST',
        body: JSON.stringify({ student_id: studentId ?? null, role_code: chosenRole, weekly_hours: weekly, weeks }),
      }),
    onSuccess: refresh,
  })
  const setStatus = useMutation({
    mutationFn: (v: { id: number; status: string }) =>
      api(`/api/roadmap/items/${v.id}`, { method: 'PATCH', body: JSON.stringify({ status: v.status }) }),
    onSuccess: refresh,
  })

  if (rm.isLoading || roles.isLoading) return <p className="text-slate-500">Loading roadmap...</p>
  if (rm.error) return <p className="text-red-600">{(rm.error as Error).message}</p>
  if (roles.error) return <p className="text-red-600">{(roles.error as Error).message}</p>
  if (!rm.data || !roles.data) return null

  const { roadmap, items, progress, student } = rm.data
  const byWeek = new Map<number, RoadmapItem[]>()
  for (const it of items) byWeek.set(it.week, [...(byWeek.get(it.week) ?? []), it])
  const input = 'rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm'

  const generate = () => {
    if (roadmap && !window.confirm('This replaces the current roadmap (the old one is archived). Continue?')) return
    gen.mutate()
  }

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      {studentId && (
        <Link to={`/students/${studentId}/skills`} className="inline-flex items-center gap-1 text-sm text-indigo-600 hover:underline">
          <ArrowLeft className="h-4 w-4" /> Back to skill profile
        </Link>
      )}

      <div className="rounded-xl bg-white p-6 shadow-sm">
        <h1 className="text-2xl font-bold text-slate-900">Learning roadmap · {student.full_name}</h1>
        <p className="text-slate-500">
          {student.roll_no}
          {roadmap && ` · ${roadmap.role_name} · ${roadmap.weekly_hours} h/week · ${roadmap.horizon_weeks} weeks`}
        </p>
      </div>

      {canEdit && (
        <Panel title={roadmap ? 'Regenerate roadmap' : 'Generate a roadmap'}
          hint="Built from the ranked skill gaps for the chosen role, fitted to the weekly hours available">
          <div className="grid gap-3 sm:grid-cols-4">
            <select value={chosenRole} onChange={(e) => setRoleCode(e.target.value)} className={input}>
              {roles.data.map((r) => <option key={r.role_code} value={r.role_code}>{r.role_name} ({r.readiness}%)</option>)}
            </select>
            <label className="flex items-center gap-2 text-sm text-slate-600">
              Hours/week
              <input type="number" min={2} max={20} value={weekly}
                onChange={(e) => setWeekly(Math.min(20, Math.max(2, Number(e.target.value) || 2)))}
                className={`${input} w-20`} />
            </label>
            <label className="flex items-center gap-2 text-sm text-slate-600">
              Weeks
              <input type="number" min={4} max={24} value={weeks}
                onChange={(e) => setWeeks(Math.min(24, Math.max(4, Number(e.target.value) || 4)))}
                className={`${input} w-20`} />
            </label>
            <button onClick={generate} disabled={gen.isPending || !chosenRole}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50">
              {gen.isPending ? 'Planning...' : roadmap ? 'Regenerate' : 'Generate roadmap'}
            </button>
          </div>
          {gen.error && <p className="mt-2 text-sm text-red-600">{(gen.error as Error).message}</p>}
        </Panel>
      )}

      {!roadmap && !canEdit && (
        <p className="rounded-xl bg-white p-6 text-slate-500">No roadmap has been created yet.</p>
      )}

      {roadmap && (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <div className="rounded-xl bg-white p-4 shadow-sm">
              <div className="text-xs uppercase text-slate-400">Readiness</div>
              <div className="text-xl font-bold text-slate-900">
                {roadmap.readiness_start}% <span className="text-slate-400">→</span>{' '}
                <span className="text-green-700">{roadmap.readiness_projected}%</span>
              </div>
              <div className="text-xs text-slate-400">projected from the top 3 gaps</div>
            </div>
            <div className="rounded-xl bg-white p-4 shadow-sm">
              <div className="text-xs uppercase text-slate-400">Planned effort</div>
              <div className="text-xl font-bold text-slate-900">{roadmap.summary.planned_hours} h</div>
              <div className="text-xs text-slate-400">over {roadmap.summary.weeks_used} weeks</div>
            </div>
            <div className="rounded-xl bg-white p-4 shadow-sm">
              <div className="text-xs uppercase text-slate-400">Progress</div>
              <div className="text-xl font-bold text-slate-900">{progress.pct}%</div>
              <div className="text-xs text-slate-400">{progress.items_done}/{progress.items_total} items done</div>
            </div>
            <div className="rounded-xl bg-white p-4 shadow-sm">
              <div className="text-xs uppercase text-slate-400">Projects</div>
              <div className="text-xl font-bold text-slate-900">{roadmap.summary.projects.length}</div>
              <div className="text-xs text-slate-400">saving about {roadmap.summary.project_hours_saved} h of practice</div>
            </div>
          </div>

          <div className="h-2 rounded bg-slate-200">
            <div className="h-2 rounded bg-green-600" style={{ width: `${progress.pct}%` }} />
          </div>

          {roadmap.summary.overflow.length > 0 && (
            <div className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">
              {roadmap.summary.overflow.length} task(s) (
              {roadmap.summary.overflow.reduce((a, o) => a + o.hours_left, 0)} h) did not fit in {roadmap.horizon_weeks} weeks:{' '}
              {roadmap.summary.overflow.map((o) => o.title).join('; ')}. Raise the weekly hours or extend the horizon, then regenerate.
            </div>
          )}
          {roadmap.summary.skills_to_assess > 0 && (
            <div className="rounded-lg bg-sky-50 p-3 text-sm text-sky-900">
              {roadmap.summary.skills_to_assess} skill(s) have too little evidence, so they start with a short
              diagnostic assessment instead of study time. Once the result is recorded, regenerate the roadmap.
              {roadmap.summary.diagnostics_skipped.length > 0 &&
                ` Not scheduled yet: ${roadmap.summary.diagnostics_skipped.join(', ')}.`}
            </div>
          )}

          {[...byWeek.keys()].sort((a, b) => a - b).map((w) => {
            const list = byWeek.get(w) ?? []
            return (
              <Panel key={w} title={`Week ${w} · ${weekRange(roadmap.start_date, w)}`}
                hint={`${list.reduce((a, i) => a + Number(i.hours), 0)} h planned`}>
                <div className="space-y-3">
                  {list.map((it) => (
                    <ItemCard key={it.id} it={it} canEdit={canEdit} busy={setStatus.isPending}
                      onStatus={(s) => setStatus.mutate({ id: it.id, status: s })} />
                  ))}
                </div>
              </Panel>
            )
          })}
          {setStatus.error && <p className="text-sm text-red-600">{(setStatus.error as Error).message}</p>}
          <p className="text-xs text-slate-400">
            Created {new Date(roadmap.created_at).toLocaleString()}{roadmap.created_by ? ` by ${roadmap.created_by}` : ''}.
            Every item is computed from the skill-gap analysis; open "Why this?" to see the numbers behind it.
          </p>
        </>
      )}
    </div>
  )
}