import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import Chart from '../components/Chart'
import Panel from '../components/Panel'
import { api } from '../lib/api'
import type { ActivePair, ClusterResult, MentorSuggestion } from '../lib/cohortTypes'
import type { EvalOptions } from '../lib/evalTypes'

export default function Cohort() {
  const [dept, setDept] = useState<number | ''>('')
  const [role, setRole] = useState('')
  const [tab, setTab] = useState<'groups' | 'mentors'>('groups')

  const opts = useQuery({ queryKey: ['eval-opts'], queryFn: () => api<EvalOptions>('/api/evaluation/options') })
  const multiDept = (opts.data?.departments.length ?? 0) > 1
  const deptCode = opts.data?.departments.find((d) => d.id === dept)?.code
  const roles = (opts.data?.roles ?? []).filter((r) => !multiDept || (deptCode && r.dept_codes.includes(deptCode)))
  const ready = !!role && (!multiDept || !!dept)
  const dq = multiDept && dept ? `&department_id=${dept}` : ''

  return (
    <div className="space-y-4 p-4">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Cohort insights</h1>
        <p className="text-sm text-slate-500">Skill-pattern groups and peer-mentor matching, measured against one target role.</p>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        {multiDept && (
          <select className="rounded border px-2 py-1.5 text-sm" value={dept}
            onChange={(e) => { setDept(e.target.value ? Number(e.target.value) : ''); setRole('') }}>
            <option value="">Department</option>
            {opts.data?.departments.map((d) => <option key={d.id} value={d.id}>{d.code}</option>)}
          </select>
        )}
        <select className="rounded border px-2 py-1.5 text-sm" value={role} onChange={(e) => setRole(e.target.value)}>
          <option value="">Target role</option>
          {roles.map((r) => <option key={r.code} value={r.code}>{r.name}</option>)}
        </select>
        {(['groups', 'mentors'] as const).map((t) => (
          <button key={t} onClick={() => setTab(t)}
            className={`rounded px-3 py-1.5 text-sm ${tab === t ? 'bg-indigo-600 text-white' : 'bg-white text-slate-700 shadow-sm'}`}>
            {t === 'groups' ? 'Skill groups' : 'Peer mentors'}
          </button>
        ))}
      </div>

      {!ready && <p className="text-sm text-slate-400">Choose a target role to begin.</p>}
      {ready && tab === 'groups' && <Groups role={role} dq={dq} />}
      {ready && tab === 'mentors' && <Mentors role={role} dq={dq} dept={dept} />}
    </div>
  )
}

function Groups({ role, dq }: { role: string; dq: string }) {
  const q = useQuery({
    queryKey: ['cohort-clusters', role, dq],
    queryFn: () => api<ClusterResult>(`/api/cohort/clusters?role_code=${encodeURIComponent(role)}${dq}`),
  })
  const r = q.data
  if (q.isLoading) return <p className="text-sm text-slate-400">Analysing...</p>
  if (q.error) return <p className="text-sm text-red-600">{(q.error as Error).message}</p>
  if (!r) return null

  return (
    <div className="space-y-4">
      <p className="text-xs text-slate-500">
        {r.n_used} of {r.n_total} students had enough evidence to be included
        {r.n_excluded > 0 && ` (${r.n_excluded} left out for having almost no evidence)`}.
        {r.silhouette != null && ` Separation ${r.silhouette}, stability ${r.stability}.`}
      </p>

      {r.status !== 'ok' && (
        <div className="rounded-xl border border-slate-300 bg-slate-50 p-4 text-sm text-slate-800">{r.message}</div>
      )}

      {r.status === 'ok' && (
        <>
          <Panel title="Student map" hint="Each dot is a student. Closer dots have more similar skill patterns; the axes have no units.">
            <Chart height={340} option={{
              tooltip: { trigger: 'item' }, legend: {},
              xAxis: { type: 'value', axisLabel: { show: false }, splitLine: { show: false } },
              yAxis: { type: 'value', axisLabel: { show: false }, splitLine: { show: false } },
              series: r.groups.map((g) => ({
                name: g.id, type: 'scatter' as const, symbolSize: 12,
                data: r.points.filter((p) => p.group === g.id)
                  .map((p) => ({ name: `${p.roll_no} ${p.name ?? ''}`, value: [p.x, p.y] })),
              })),
            }} />
          </Panel>

          <div className="grid gap-4 md:grid-cols-2">
            {r.groups.map((g) => (
              <Panel key={g.id} title={`${g.id} · ${g.size} students`} hint={`Average readiness ${g.readiness}%`}>
                <p className="text-sm text-slate-700">
                  <b>Stronger in:</b> {g.strengths.join(', ') || 'no clear strengths'}
                </p>
                <p className="text-sm text-slate-700">
                  <b>Weaker in:</b> {g.weaknesses.join(', ') || 'no clear weaknesses'}
                </p>
                <details className="mt-2 text-sm">
                  <summary className="cursor-pointer text-indigo-600">Show students</summary>
                  <ul className="mt-1 max-h-48 overflow-y-auto">
                    {g.members.map((m) => (
                      <li key={m.roll_no} className="flex justify-between py-0.5">
                        <span>{m.roll_no} {m.name}</span><span className="text-slate-500">{m.readiness}%</span>
                      </li>
                    ))}
                  </ul>
                </details>
              </Panel>
            ))}
          </div>
        </>
      )}
    </div>
  )
}

function Mentors({ role, dq, dept }: { role: string; dq: string; dept: number | '' }) {
  const qc = useQueryClient()
  const [below, setBelow] = useState(60)
  const [picked, setPicked] = useState<Set<string>>(new Set())
  const [consent, setConsent] = useState(false)
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null)

  const pairsQ = useQuery({
    queryKey: ['mentor-pairs', dq],
    queryFn: () => api<ActivePair[]>(`/api/cohort/mentors/pairs?${dq.slice(1)}`),
  })
  const suggest = useMutation({
    mutationFn: () => api<MentorSuggestion>(
      `/api/cohort/mentors/suggest?role_code=${encodeURIComponent(role)}&mentee_below=${below}${dq}`),
    onSuccess: (r) => { setPicked(new Set(r.pairs.map((p) => p.mentee.id))); setConsent(false); setMsg(null) },
  })
  const confirm = useMutation({
    mutationFn: () => api<{ created: number }>('/api/cohort/mentors/confirm', {
      method: 'POST',
      body: JSON.stringify({
        role_code: role, department_id: dept || undefined, consent_confirmed: consent,
        pairs: (suggest.data?.pairs ?? []).filter((p) => picked.has(p.mentee.id))
          .map((p) => ({ mentee_id: p.mentee.id, mentor_id: p.mentor.id, skill_codes: p.skills.map((s) => s.code) })),
      }),
    }),
    onSuccess: (r) => {
      setMsg({ ok: true, text: `${r.created} pairing(s) saved.` })
      suggest.reset()
      qc.invalidateQueries({ queryKey: ['mentor-pairs'] })
    },
    onError: (e) => setMsg({ ok: false, text: (e as Error).message }),
  })
  const end = useMutation({
    mutationFn: (id: number) => api(`/api/cohort/mentors/pairs/${id}/end?${dq.slice(1)}`, { method: 'POST' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['mentor-pairs'] }),
  })

  const s = suggest.data
  const toggle = (id: string) => setPicked((p) => { const n = new Set(p); n.has(id) ? n.delete(id) : n.add(id); return n })

  return (
    <div className="space-y-4">
      <Panel title="Suggest pairings" hint="Mentors are students who are confidently strong on the skills a mentee is weak in. Each mentor takes at most 2 new mentees.">
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <label>Mentees are students below
            <input type="number" min={10} max={95} value={below} onChange={(e) => setBelow(Number(e.target.value))}
              className="mx-1 w-16 rounded border px-1 py-0.5" />% readiness
          </label>
          <button className="rounded bg-indigo-600 px-3 py-1.5 text-white disabled:opacity-40"
            disabled={suggest.isPending} onClick={() => suggest.mutate()}>
            {suggest.isPending ? 'Matching...' : 'Suggest'}
          </button>
        </div>
        {suggest.error && <p className="mt-2 text-sm text-red-600">{(suggest.error as Error).message}</p>}
      </Panel>

      {s && (
        <Panel title={`${s.pairs.length} suggested pairing(s)`}
          hint={`${s.mentees} possible mentees, ${s.mentors} possible mentors. Untick any pair you do not want.`}>
          {s.pairs.length === 0 && <p className="text-sm text-slate-500">No pairing gives a meaningful benefit right now.</p>}
          <div className="divide-y">
            {s.pairs.map((p) => (
              <label key={p.mentee.id} className="flex cursor-pointer items-start gap-3 py-2 text-sm">
                <input type="checkbox" className="mt-1" checked={picked.has(p.mentee.id)} onChange={() => toggle(p.mentee.id)} />
                <div>
                  <div>
                    <b>{p.mentor.roll_no} {p.mentor.name}</b> (year {p.mentor.year}, {p.mentor.readiness}%) will help{' '}
                    <b>{p.mentee.roll_no} {p.mentee.name}</b> (year {p.mentee.year}, {p.mentee.readiness}%)
                  </div>
                  <div className="text-xs text-slate-500">
                    {p.skills.map((k) => `${k.name}: ${k.mentee}% to ${k.mentor}%`).join(' · ')}
                  </div>
                </div>
              </label>
            ))}
          </div>
          {s.unmatched.length > 0 && (
            <p className="mt-2 text-xs text-slate-500">
              No suitable mentor found for: {s.unmatched.map((u) => u.roll_no).join(', ')}.
            </p>
          )}
          {s.pairs.length > 0 && (
            <div className="mt-3 space-y-2 border-t pt-3">
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
                Both students in every selected pair have agreed to take part.
              </label>
              <button className="rounded bg-emerald-600 px-3 py-1.5 text-sm text-white disabled:opacity-40"
                disabled={!consent || picked.size === 0 || confirm.isPending} onClick={() => confirm.mutate()}>
                Confirm {picked.size} pairing(s)
              </button>
            </div>
          )}
        </Panel>
      )}
      {msg && <p className={`text-sm ${msg.ok ? 'text-green-700' : 'text-red-600'}`}>{msg.text}</p>}

      <Panel title="Active pairings">
        {pairsQ.data?.length === 0 && <p className="text-sm text-slate-400">None yet.</p>}
        <div className="divide-y">
          {pairsQ.data?.map((p) => (
            <div key={p.id} className="flex items-center justify-between py-2 text-sm">
              <span>{p.mentor_roll} {p.mentor} mentors {p.mentee_roll} {p.mentee}
                <span className="text-xs text-slate-400"> · {p.skills.join(', ')}</span></span>
              <button className="text-xs text-red-600" onClick={() => end.mutate(p.id)}>End</button>
            </div>
          ))}
        </div>
      </Panel>
    </div>
  )
}