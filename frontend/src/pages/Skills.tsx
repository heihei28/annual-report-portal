import { useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import type { EChartsOption } from 'echarts'
import { api } from '../lib/api'
import { C } from '../lib/colors'
import { todayLocal } from '../lib/refresh'
import type { RoleReadiness, SkillProfile } from '../lib/competencyTypes'
import Chart from '../components/Chart'
import Panel from '../components/Panel'
import { useAuth } from '../store/auth'
import GapPanel from '../components/GapPanel'
import SkillGraph from '../components/SkillGraph'

const STATUS: Record<string, string> = {
  met: 'bg-green-100 text-green-700',
  close: 'bg-sky-100 text-sky-700',
  gap: 'bg-red-100 text-red-700',
  unassessed: 'bg-slate-100 text-slate-500',
}

const SOURCES = [
  { v: 'coding_assessment', l: 'Coding assessment' },
  { v: 'project_rubric', l: 'Project rubric' },
  { v: 'faculty_rubric', l: 'Faculty / lab rubric' },
  { v: 'certification', l: 'Certification' },
]

function EvidenceForm({ studentId, skills }: { studentId: string; skills: SkillProfile['skills'] }) {
  const qc = useQueryClient()
  const [f, setF] = useState({
    skill_code: skills[0]?.code ?? '', source: 'coding_assessment', title: '',
    raw_score: '', max_score: '100', evidence_date: todayLocal(),
  })
  const add = useMutation({
    mutationFn: () =>
      api('/api/competency/evidence', {
        method: 'POST',
        body: JSON.stringify({
          student_id: studentId, skill_code: f.skill_code, source: f.source, title: f.title.trim(),
          raw_score: Number(f.raw_score), max_score: Number(f.max_score), evidence_date: f.evidence_date,
        }),
      }),
    onSuccess: () => {
      setF({ ...f, title: '', raw_score: '' })
      void qc.invalidateQueries({ queryKey: ['skills'] })
    },
  })
  const input = 'rounded-lg border border-slate-300 px-3 py-2 text-sm'
  const submit = (e: FormEvent) => {
    e.preventDefault()
    add.mutate()
  }
  return (
    <Panel title="Add skill evidence" hint="Recorded in the evidence ledger; the profile updates immediately and the student is notified">
      <form onSubmit={submit} className="grid gap-3 sm:grid-cols-3">
        <select value={f.skill_code} onChange={(e) => setF({ ...f, skill_code: e.target.value })} className={input}>
          {skills.map((s) => <option key={s.code} value={s.code}>{s.name}</option>)}
        </select>
        <select value={f.source} onChange={(e) => setF({ ...f, source: e.target.value })} className={input}>
          {SOURCES.map((s) => <option key={s.v} value={s.v}>{s.l}</option>)}
        </select>
        <input required minLength={3} placeholder="Title, e.g. Hackathon coding round" value={f.title}
          onChange={(e) => setF({ ...f, title: e.target.value })} className={input} />
        <input required type="number" step="0.1" min="0" placeholder="Score" value={f.raw_score}
          onChange={(e) => setF({ ...f, raw_score: e.target.value })} className={input} />
        <input required type="number" min="1" placeholder="Out of" value={f.max_score}
          onChange={(e) => setF({ ...f, max_score: e.target.value })} className={input} />
        <input required type="date" max={todayLocal()} value={f.evidence_date}
          onChange={(e) => setF({ ...f, evidence_date: e.target.value })} className={input} />
        <div className="sm:col-span-3">
          <button disabled={add.isPending}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50">
            {add.isPending ? 'Saving...' : 'Add evidence'}
          </button>
          {add.isSuccess && <span className="ml-3 text-sm text-green-700">Saved. Profile updated.</span>}
          {add.error && <span className="ml-3 text-sm text-red-600">{(add.error as Error).message}</span>}
        </div>
      </form>
    </Panel>
  )
}

export default function Skills() {
  const { studentId } = useParams()
  const { profile: me } = useAuth()
  const qc = useQueryClient()
  const isStaff = me?.role === 'faculty' || me?.role === 'hod' || me?.role === 'admin'
  const canRecompute = me?.role === 'hod' || me?.role === 'admin'
  const qs = studentId ? `?student_id=${studentId}` : ''
  const [roleCode, setRoleCode] = useState<string | null>(null)
  const [group, setGroup] = useState('all')

  const prof = useQuery({
    queryKey: ['skills', 'profile', studentId ?? 'me'],
    queryFn: () => api<SkillProfile>(`/api/competency/profile${qs}`),
  })
  const ready = useQuery({
    queryKey: ['skills', 'readiness', studentId ?? 'me'],
    queryFn: () => api<RoleReadiness[]>(`/api/competency/readiness${qs}`),
  })
  const recompute = useMutation({
    mutationFn: () => api('/api/competency/recompute', { method: 'POST' }),
    onSuccess: () => setTimeout(() => void qc.invalidateQueries({ queryKey: ['skills'] }), 8000),
  })

  if (prof.isLoading || ready.isLoading) return <p className="text-slate-500">Loading skill profile...</p>
  if (prof.error) return <p className="text-red-600">{(prof.error as Error).message}</p>
  if (ready.error) return <p className="text-red-600">{(ready.error as Error).message}</p>
  if (!prof.data || !ready.data) return null

  const p = prof.data
  const roles = ready.data
  const current = roles.find((r) => r.role_code === roleCode) ?? roles[0]
  const groups = ['all', ...p.radar.map((r) => r.group)]
  const shown = p.skills.filter((s) => group === 'all' || s.group === group)

  const radar: EChartsOption = {
    tooltip: {},
    radar: { indicator: p.radar.map((r) => ({ name: r.group, max: 100 })), radius: '62%' },
    series: [{
      type: 'radar',
      data: [{ name: 'Proficiency', value: p.radar.map((r) => r.score),
               areaStyle: { opacity: 0.2 }, itemStyle: { color: C.indigo } }],
    }],
  }

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      {studentId && (
        <Link to={`/students/${studentId}`} className="inline-flex items-center gap-1 text-sm text-indigo-600 hover:underline">
          <ArrowLeft className="h-4 w-4" /> Back to student
        </Link>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-white p-6 shadow-sm">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Skill profile · {p.student.full_name}</h1>
          <p className="text-slate-500">
            {p.student.roll_no} · {p.student.department.code} · Year {p.student.year}
          </p>
          <Link to={studentId ? `/students/${studentId}/roadmap` : '/roadmap'}
            className="text-sm text-indigo-600 hover:underline">
            View learning roadmap
          </Link>
        </div>
        {canRecompute && (
          <div className="text-right">
            <button onClick={() => recompute.mutate()} disabled={recompute.isPending}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm hover:bg-slate-50 disabled:opacity-50">
              Recompute department profiles
            </button>
            {recompute.isSuccess && <p className="mt-1 text-xs text-slate-500">Started. Refreshing in a few seconds.</p>}
          </div>
        )}
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Competency profile" hint="Average proficiency per skill group, from assessed skills only">
          <Chart option={radar} height={320} />
          <p className="text-xs text-slate-400">
            {p.radar.map((r) => `${r.group}: ${r.assessed}/${r.total} skills assessed`).join(' · ')}
          </p>
        </Panel>

        <Panel title="Job-role readiness" hint="Click a role to see the skill-by-skill breakdown">
          <div className="space-y-3">
            {roles.map((r) => (
              <button key={r.role_code} onClick={() => setRoleCode(r.role_code)}
                className={`block w-full rounded-lg border p-3 text-left ${current?.role_code === r.role_code ? 'border-indigo-500 bg-indigo-50/50' : 'border-slate-200 hover:bg-slate-50'}`}>
                <div className="flex items-center justify-between text-sm">
                  <span className="font-medium text-slate-900">{r.role_name}</span>
                  <span className="font-bold text-slate-900">{r.readiness}%</span>
                </div>
                <div className="mt-2 h-2 rounded bg-slate-100">
                  <div className="h-2 rounded bg-indigo-600" style={{ width: `${r.readiness}%` }} />
                </div>
                <div className="mt-1 text-xs text-slate-400">Evidence confidence {r.confidence}%</div>
              </button>
            ))}
          </div>
        </Panel>
      </div>

      {current && (
        <Panel title={`${current.role_name}: required vs current`} hint="Sorted by importance x gap. Phase 2 will turn this into a prioritised recommendation list.">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-xs uppercase text-slate-400">
                <tr>
                  <th className="py-2">Skill</th><th className="py-2">Required</th><th className="py-2">Current</th>
                  <th className="py-2">Confidence</th><th className="py-2">Importance</th><th className="py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {current.skills.map((s) => (
                  <tr key={s.code}>
                    <td className="py-2 font-medium text-slate-900">{s.name}</td>
                    <td className="py-2">{s.required}%</td>
                    <td className="py-2">
                      {s.proficiency}%
                      <div className="mt-1 h-1.5 w-24 rounded bg-slate-100">
                        <div className={`h-1.5 rounded ${s.status === 'met' ? 'bg-green-500' : s.status === 'close' ? 'bg-sky-500' : 'bg-red-500'}`}
                          style={{ width: `${s.proficiency}%` }} />
                      </div>
                    </td>
                    <td className="py-2">{s.confidence}%</td>
                    <td className="py-2">{'●'.repeat(s.importance)}</td>
                    <td className="py-2">
                      <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${STATUS[s.status]}`}>
                        {s.status === 'unassessed' ? 'not enough evidence' : s.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      )}
      {current && (
        <GapPanel key={`gap-${current.role_code}-${studentId ?? 'me'}`} studentId={studentId} roleCode={current.role_code} />
      )}
      {current && (
        <SkillGraph key={`graph-${current.role_code}-${studentId ?? 'me'}`} studentId={studentId} roleCode={current.role_code} />
      )}

      <Panel title="All skills and the evidence behind them" hint="Open 'Why?' to see exactly which evidence produced each number">
        <div className="mb-3 flex flex-wrap gap-2">
          {groups.map((g) => (
            <button key={g} onClick={() => setGroup(g)}
              className={`rounded-full px-3 py-1 text-xs ${group === g ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'}`}>
              {g === 'all' ? 'All groups' : g}
            </button>
          ))}
        </div>
        <div className="divide-y">
          {shown.map((s) => (
            <div key={s.code} className="py-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-medium text-slate-900">{s.name}</span>
                  <span className="ml-2 text-xs text-slate-400">{s.group}</span>
                </div>
                <div className="text-sm text-slate-600">
                  {s.proficiency === null ? 'No evidence yet' : `${s.proficiency}% · confidence ${s.confidence}% · ${s.evidence_count} item(s)`}
                </div>
              </div>
              {s.trace && (
                <details className="mt-1 text-sm">
                  <summary className="cursor-pointer text-indigo-600">Why?</summary>
                  <ul className="mt-2 space-y-1 rounded-lg bg-slate-50 p-3 text-xs text-slate-600">
                    {s.trace.top.map((t, i) => (
                      <li key={i}>
                        <b>{t.label}</b> · {t.source} · scored {t.score}% · weight {t.weight}
                        {t.date ? ` · ${t.date}` : ''}
                      </li>
                    ))}
                    <li className="text-slate-400">
                      Total evidence weight {s.trace.total_weight} across {s.trace.n} item(s). Newer and more reliable
                      evidence counts more; more total weight means higher confidence.
                    </li>
                  </ul>
                </details>
              )}
            </div>
          ))}
        </div>
      </Panel>

      {isStaff && studentId && <EvidenceForm studentId={studentId} skills={p.skills} />}
    </div>
  )
}