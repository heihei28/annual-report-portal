import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import KpiCard from '../components/KpiCard'
import Panel from '../components/Panel'
import { api } from '../lib/api'
import type { EvalOptions } from '../lib/evalTypes'
import type { SavedPlan, TeamPlan } from '../lib/teamTypes'

const toPairs = (text: string) =>
  text.split('\n').map((l) => l.split(/[\s,;]+/).filter(Boolean)).filter((p) => p.length > 0)
const toRolls = (text: string) => text.split(/[\s,;]+/).filter(Boolean)

export default function Teams() {
  const qc = useQueryClient()
  const [dept, setDept] = useState<number | ''>('')
  const [role, setRole] = useState('')
  const [size, setSize] = useState(4)
  const [year, setYear] = useState<number | ''>('')
  const [rolls, setRolls] = useState('')
  const [apart, setApart] = useState('')
  const [together, setTogether] = useState('')
  const [name, setName] = useState('')
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null)

  const opts = useQuery({ queryKey: ['eval-opts'], queryFn: () => api<EvalOptions>('/api/evaluation/options') })
  const multiDept = (opts.data?.departments.length ?? 0) > 1
  const deptCode = opts.data?.departments.find((d) => d.id === dept)?.code
  const roles = (opts.data?.roles ?? []).filter((r) => !multiDept || (deptCode && r.dept_codes.includes(deptCode)))
  const dq = multiDept && dept ? `?department_id=${dept}` : ''

  const saved = useQuery({ queryKey: ['team-plans', dq], queryFn: () => api<SavedPlan[]>(`/api/teams/plans${dq}`) })

  const build = useMutation({
    mutationFn: () => api<TeamPlan>('/api/teams/plan', {
      method: 'POST',
      body: JSON.stringify({
        role_code: role, department_id: multiDept ? dept : undefined, team_size: size,
        year: year || undefined, roll_nos: rolls.trim() ? toRolls(rolls) : undefined,
        avoid: toPairs(apart), together: toPairs(together),
      }),
    }),
    onSuccess: (p) => { setMsg(null); setName(`${p.role.name} teams`) },
  })
  const save = useMutation({
    mutationFn: () => api<{ id: number }>('/api/teams/plans', {
      method: 'POST',
      body: JSON.stringify({
        name, role_code: role, department_id: multiDept ? dept : undefined, team_size: size,
        year: year || undefined,
        assignment: build.data?.assignment,
      }),
    }),
    onSuccess: () => { setMsg({ ok: true, text: 'Team plan saved.' }); qc.invalidateQueries({ queryKey: ['team-plans'] }) },
    onError: (e) => setMsg({ ok: false, text: (e as Error).message }),
  })

  const p = build.data
  const ready = !!role && (!multiDept || !!dept)

  return (
    <div className="space-y-4 p-4">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Team builder</h1>
        <p className="text-sm text-slate-500">
          Balanced teams where every team covers the skills a project needs and no team is much stronger than another.
        </p>
      </div>

      <Panel title="Settings">
        <div className="grid gap-3 md:grid-cols-2">
          <div className="flex flex-wrap items-center gap-2 text-sm">
            {multiDept && (
              <select className="rounded border px-2 py-1.5" value={dept}
                onChange={(e) => { setDept(e.target.value ? Number(e.target.value) : ''); setRole('') }}>
                <option value="">Department</option>
                {opts.data?.departments.map((d) => <option key={d.id} value={d.id}>{d.code}</option>)}
              </select>
            )}
            <select className="rounded border px-2 py-1.5" value={role} onChange={(e) => setRole(e.target.value)}>
              <option value="">Project needs the skills of...</option>
              {roles.map((r) => <option key={r.code} value={r.code}>{r.name}</option>)}
            </select>
            <label>Team size
              <select className="ml-1 rounded border px-2 py-1.5" value={size} onChange={(e) => setSize(Number(e.target.value))}>
                {[2, 3, 4, 5, 6].map((n) => <option key={n}>{n}</option>)}
              </select>
            </label>
            <label>Year
              <select className="ml-1 rounded border px-2 py-1.5" value={year}
                onChange={(e) => setYear(e.target.value ? Number(e.target.value) : '')}>
                <option value="">All</option>
                {[1, 2, 3, 4].map((n) => <option key={n} value={n}>{n}</option>)}
              </select>
            </label>
          </div>
          <textarea className="h-16 rounded border p-2 text-sm"
            placeholder="Only these roll numbers (optional). Leave empty to use everyone with enough evidence, up to 60."
            value={rolls} onChange={(e) => setRolls(e.target.value)} />
          <textarea className="h-16 rounded border p-2 text-sm"
            placeholder={'Keep apart (optional): one pair per line\nCSE001 CSE014'} value={apart}
            onChange={(e) => setApart(e.target.value)} />
          <textarea className="h-16 rounded border p-2 text-sm"
            placeholder={'Keep together (optional): one pair per line\nCSE002 CSE003'} value={together}
            onChange={(e) => setTogether(e.target.value)} />
        </div>
        <div className="mt-3 flex items-center gap-3">
          <button className="rounded bg-indigo-600 px-4 py-1.5 text-sm text-white disabled:opacity-40"
            disabled={!ready || build.isPending} onClick={() => build.mutate()}>
            {build.isPending ? 'Working on it... (can take up to a minute)' : 'Form teams'}
          </button>
          {build.error && <span className="text-sm text-red-600">{(build.error as Error).message}</span>}
        </div>
      </Panel>

      {p && (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <KpiCard label="Students / teams" value={`${p.summary.students} / ${p.summary.teams}`} />
            <KpiCard label="Skill coverage per team" value={`${p.summary.coverage_pct}%`} />
            <KpiCard label="Strength gap (points)" value={String(p.summary.spread)} />
            <KpiCard label="Left out (no evidence)" value={String(p.summary.excluded)} />
          </div>
          <p className="text-sm text-slate-600">
            {p.status_text}. For comparison, shuffling students at random would give about{' '}
            <b>{p.summary.baseline.coverage_pct}%</b> coverage and a strength gap of <b>{p.summary.baseline.spread}</b> points.
          </p>

          <div className="grid gap-4 md:grid-cols-2">
            {p.teams.map((t) => (
              <Panel key={t.no} title={`Team ${t.no}`} hint={`${t.size} students · average readiness ${t.avg_readiness}%`}>
                <ul className="mb-2 divide-y text-sm">
                  {t.members.map((m) => (
                    <li key={m.student_id} className="py-1">
                      <div className="flex justify-between">
                        <span>{m.roll_no} {m.name}</span><span className="text-slate-500">{m.readiness}%</span>
                      </div>
                      <div className="text-xs text-slate-400">{m.covers.join(', ') || 'no skill at the covering level'}</div>
                    </li>
                  ))}
                </ul>
                <div className="flex flex-wrap gap-1 text-xs">
                  {t.covered.map((c) => <span key={c} className="rounded bg-green-100 px-2 py-0.5 text-green-800">{c}</span>)}
                  {t.missing.map((c) => <span key={c} className="rounded bg-red-100 px-2 py-0.5 text-red-800">missing: {c}</span>)}
                </div>
              </Panel>
            ))}
          </div>

          <Panel title="Save this plan" hint="Saving records the teams; nobody is notified.">
            <div className="flex flex-wrap items-center gap-2">
              <input className="w-72 rounded border px-2 py-1.5 text-sm" value={name} onChange={(e) => setName(e.target.value)} />
              <button className="rounded bg-emerald-600 px-3 py-1.5 text-sm text-white disabled:opacity-40"
                disabled={name.trim().length < 3 || save.isPending} onClick={() => save.mutate()}>Save</button>
              {msg && <span className={`text-sm ${msg.ok ? 'text-green-700' : 'text-red-600'}`}>{msg.text}</span>}
            </div>
          </Panel>
        </>
      )}

      <Panel title="Saved plans">
        {saved.data?.length === 0 && <p className="text-sm text-slate-400">None yet.</p>}
        <div className="space-y-2">
          {saved.data?.map((s) => (
            <details key={s.id} className="rounded border px-3 py-2 text-sm">
              <summary className="cursor-pointer">
                <b>{s.name}</b>
                <span className="text-xs text-slate-500">
                  {' '}· {s.metrics.teams} teams · coverage {s.metrics.coverage_pct}% · gap {s.metrics.spread}
                </span>
              </summary>
              <div className="mt-2 grid gap-2 md:grid-cols-2">
                {s.teams.map((t) => (
                  <div key={t.no}>
                    <div className="font-medium">Team {t.no}</div>
                    <ul className="text-xs text-slate-600">{t.members.map((m) => <li key={m}>{m}</li>)}</ul>
                  </div>
                ))}
              </div>
            </details>
          ))}
        </div>
      </Panel>
    </div>
  )
}