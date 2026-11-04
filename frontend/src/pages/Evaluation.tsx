import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import Chart from '../components/Chart'
import KpiCard from '../components/KpiCard'
import Panel from '../components/Panel'
import { api } from '../lib/api'
import type { EvalOptions, EvalReport, Intervention } from '../lib/evalTypes'

const f = (x: number | null | undefined, d = 1) => (x == null ? '-' : x.toFixed(d))
const ci = (x?: [number, number] | null) => (x ? `${f(x[0])} to ${f(x[1])}` : '-')
const VERDICT_STYLE: Record<string, string> = {
  improved_vs_comparison: 'border-green-300 bg-green-50 text-green-900',
  improved_uncontrolled: 'border-amber-300 bg-amber-50 text-amber-900',
  inconclusive: 'border-amber-300 bg-amber-50 text-amber-900',
  no_clear_change: 'border-slate-300 bg-slate-50 text-slate-800',
  too_few: 'border-slate-300 bg-slate-50 text-slate-800',
  declined: 'border-red-300 bg-red-50 text-red-900',
  worse_than_comparison: 'border-red-300 bg-red-50 text-red-900',
}

export default function Evaluation() {
  const qc = useQueryClient()
  const [sel, setSel] = useState<number | null>(null)
  const [name, setName] = useState('')
  const [role, setRole] = useState('')
  const [dept, setDept] = useState<number | ''>('')

  const list = useQuery({ queryKey: ['eval-list'], queryFn: () => api<Intervention[]>('/api/evaluation/interventions') })
  const opts = useQuery({ queryKey: ['eval-opts'], queryFn: () => api<EvalOptions>('/api/evaluation/options') })
  const multiDept = (opts.data?.departments.length ?? 0) > 1
  const deptCode = opts.data?.departments.find((d) => d.id === dept)?.code
  const roleChoices = (opts.data?.roles ?? []).filter((r) => !multiDept || (deptCode && r.dept_codes.includes(deptCode)))

  const create = useMutation({
    mutationFn: () =>
      api<{ id: number }>('/api/evaluation/interventions', {
        method: 'POST',
        body: JSON.stringify({ name, role_code: role, department_id: multiDept ? dept : undefined }),
      }),
    onSuccess: (r) => {
      setName('')
      qc.invalidateQueries({ queryKey: ['eval-list'] })
      setSel(r.id)
    },
  })

  const current = list.data?.find((i) => i.id === sel) ?? null

  return (
    <div className="space-y-4 p-4">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Programme impact</h1>
        <p className="text-sm text-slate-500">
          Did a programme actually raise job readiness? Take a before and an after snapshot, ideally with a comparison group.
        </p>
      </div>

      <Panel title="New programme" hint="Pick the target job role the programme prepares students for.">
        <div className="flex flex-wrap items-end gap-2">
          <input className="w-64 rounded border px-2 py-1.5 text-sm" placeholder="Programme name" value={name}
            onChange={(e) => setName(e.target.value)} />
          {multiDept && (
            <select className="rounded border px-2 py-1.5 text-sm" value={dept}
              onChange={(e) => { setDept(e.target.value ? Number(e.target.value) : ''); setRole('') }}>
              <option value="">Department</option>
              {opts.data?.departments.map((d) => <option key={d.id} value={d.id}>{d.code}</option>)}
            </select>
          )}
          <select className="rounded border px-2 py-1.5 text-sm" value={role} onChange={(e) => setRole(e.target.value)}>
            <option value="">Target role</option>
            {roleChoices.map((r) => <option key={r.code} value={r.code}>{r.name}</option>)}
          </select>
          <button className="rounded bg-indigo-600 px-3 py-1.5 text-sm text-white disabled:opacity-40"
            disabled={name.trim().length < 3 || !role || (multiDept && !dept) || create.isPending}
            onClick={() => create.mutate()}>
            Create
          </button>
        </div>
        {create.error && <p className="mt-2 text-sm text-red-600">{(create.error as Error).message}</p>}
      </Panel>

      <Panel title="Programmes">
        {list.isLoading && <p className="text-sm text-slate-400">Loading...</p>}
        {list.data?.length === 0 && <p className="text-sm text-slate-400">None yet.</p>}
        <div className="divide-y">
          {list.data?.map((i) => (
            <button key={i.id} onClick={() => setSel(i.id)}
              className={`flex w-full items-center justify-between px-2 py-2 text-left text-sm hover:bg-slate-50 ${sel === i.id ? 'bg-indigo-50' : ''}`}>
              <span className="font-medium text-slate-800">{i.name}</span>
              <span className="text-xs text-slate-500">
                {i.role_code} · {i.members} students · before {i.pre} / after {i.post} · {i.status}
              </span>
            </button>
          ))}
        </div>
      </Panel>

      {current && <Detail key={current.id} iv={current} />}
    </div>
  )
}

function Detail({ iv }: { iv: Intervention }) {
  const qc = useQueryClient()
  const [rolls, setRolls] = useState('')
  const [group, setGroup] = useState<'treatment' | 'comparison'>('treatment')
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null)

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ['eval-list'] })
    qc.invalidateQueries({ queryKey: ['eval-report', iv.id] })
  }
  const report = useQuery({
    queryKey: ['eval-report', iv.id],
    queryFn: () => api<EvalReport>(`/api/evaluation/interventions/${iv.id}/report`),
  })
  const add = useMutation({
    mutationFn: () =>
      api<{ added: number; total: number }>(`/api/evaluation/interventions/${iv.id}/members`, {
        method: 'POST',
        body: JSON.stringify({ roll_nos: rolls.split(/[\s,;]+/).filter(Boolean), group }),
      }),
    onSuccess: (r) => { setMsg({ ok: true, text: `Added ${r.added}. ${r.total} students in total.` }); setRolls(''); refresh() },
    onError: (e) => setMsg({ ok: false, text: (e as Error).message }),
  })
  const snap = useMutation({
    mutationFn: (phase: 'pre' | 'post') =>
      api<{ phase: string; saved: number; skipped_no_before: number; skipped_no_role: number }>(
        `/api/evaluation/interventions/${iv.id}/snapshot`, { method: 'POST', body: JSON.stringify({ phase }) }),
    onSuccess: (r) => {
      setMsg({ ok: true, text: `Saved the '${r.phase === 'pre' ? 'before' : 'after'}' snapshot for ${r.saved} students.` })
      refresh()
    },
    onError: (e) => setMsg({ ok: false, text: (e as Error).message }),
  })

  const r = report.data
  const busy = add.isPending || snap.isPending

  return (
    <div className="space-y-4">
      <Panel title={iv.name} hint={`Target role: ${iv.role_code} · status: ${iv.status}`}>
        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <div className="mb-1 text-xs font-semibold uppercase text-slate-400">1. Add students (roll numbers)</div>
            <textarea className="h-20 w-full rounded border p-2 text-sm" placeholder="Paste roll numbers separated by spaces, commas or new lines"
              value={rolls} onChange={(e) => setRolls(e.target.value)} disabled={iv.status !== 'planned'} />
            <div className="mt-1 flex gap-2">
              <select className="rounded border px-2 py-1 text-sm" value={group}
                onChange={(e) => setGroup(e.target.value as 'treatment' | 'comparison')} disabled={iv.status !== 'planned'}>
                <option value="treatment">Programme group</option>
                <option value="comparison">Comparison group</option>
              </select>
              <button className="rounded bg-slate-800 px-3 py-1 text-sm text-white disabled:opacity-40"
                disabled={busy || !rolls.trim() || iv.status !== 'planned'} onClick={() => add.mutate()}>Add</button>
            </div>
          </div>
          <div>
            <div className="mb-1 text-xs font-semibold uppercase text-slate-400">2. Snapshots</div>
            <div className="flex flex-wrap gap-2">
              <button className="rounded bg-indigo-600 px-3 py-1.5 text-sm text-white disabled:opacity-40"
                disabled={busy || iv.members === 0 || iv.post > 0} onClick={() => snap.mutate('pre')}>
                Take BEFORE snapshot
              </button>
              <button className="rounded bg-emerald-600 px-3 py-1.5 text-sm text-white disabled:opacity-40"
                disabled={busy || iv.pre === 0} onClick={() => snap.mutate('post')}>
                Take AFTER snapshot
              </button>
            </div>
            <p className="mt-1 text-xs text-slate-400">
              Each snapshot recalculates every student's skills first, so it can take up to a minute. Add all students before the
              BEFORE snapshot; membership is locked after it.
            </p>
            {snap.isPending && <p className="mt-1 text-sm text-slate-500">Working...</p>}
          </div>
        </div>
        {msg && <p className={`mt-3 text-sm ${msg.ok ? 'text-green-700' : 'text-red-600'}`}>{msg.text}</p>}
      </Panel>

      {report.isLoading && <p className="text-sm text-slate-400">Loading report...</p>}

      {r && (
        <>
          <div className={`rounded-xl border p-4 text-sm ${VERDICT_STYLE[r.verdict.code] ?? ''}`}>
            <div className="font-semibold">Verdict</div>
            <div>{r.verdict.text}</div>
          </div>

          {r.warnings.length > 0 && (
            <Panel title="Read this before trusting the result">
              <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">
                {r.warnings.map((w, i) => <li key={i}>{w}</li>)}
              </ul>
            </Panel>
          )}

          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <KpiCard label="Students compared" value={String(r.treatment.n)} />
            <KpiCard label="Average change (points)" value={r.treatment.n ? f(r.treatment.mean_change) : '-'} />
            <KpiCard label="95% interval" value={ci(r.treatment.ci95_change)} />
            <KpiCard label="Share of possible gain" value={r.treatment.hake_gain == null ? '-' : `${f(r.treatment.hake_gain * 100, 0)}%`} />
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <Panel title="Readiness before and after" hint="Average job-role readiness (0-100)">
              <Chart height={280} option={{
                tooltip: { trigger: 'axis' }, legend: {},
                xAxis: { type: 'category', data: ['Programme group', 'Comparison group'] },
                yAxis: { type: 'value', min: 0, max: 100 },
                series: [
                  { name: 'Before', type: 'bar', data: [r.treatment.mean_pre ?? 0, r.comparison_group?.mean_pre ?? 0] },
                  { name: 'After', type: 'bar', data: [r.treatment.mean_post ?? 0, r.comparison_group?.mean_post ?? 0] },
                ],
              }} />
            </Panel>
            <Panel title="Where the programme group improved" hint="Average change in proficiency per skill (points)">
              <Chart height={280} option={{
                tooltip: { trigger: 'axis' },
                grid: { left: 130, right: 20, top: 10, bottom: 20 },
                xAxis: { type: 'value' },
                yAxis: { type: 'category', inverse: true, data: r.skills.slice(0, 10).map((s) => s.name) },
                series: [{ type: 'bar', data: r.skills.slice(0, 10).map((s) => s.change) }],
              }} />
            </Panel>
          </div>

          <Panel title="The numbers" hint="For the annual report and for anyone who wants to check the working">
            <table className="w-full text-sm">
              <tbody className="divide-y">
                <tr><td className="py-1 text-slate-500">Programme group: before to after</td>
                  <td>{f(r.treatment.mean_pre)} to {f(r.treatment.mean_post)} (n = {r.treatment.n})</td></tr>
                <tr><td className="py-1 text-slate-500">Improved / unchanged / declined</td>
                  <td>{r.treatment.improved ?? '-'} / {r.treatment.unchanged ?? '-'} / {r.treatment.declined ?? '-'}</td></tr>
                <tr><td className="py-1 text-slate-500">Paired t-test p / Wilcoxon p</td>
                  <td>{f(r.treatment.t_p, 4)} / {f(r.treatment.wilcoxon_p, 4)}</td></tr>
                <tr><td className="py-1 text-slate-500">Effect size (Cohen's dz)</td><td>{f(r.treatment.cohens_dz, 2)}</td></tr>
                {r.comparison && (
                  <>
                    <tr><td className="py-1 text-slate-500">Comparison group change</td>
                      <td>{f(r.comparison.comparison_change)} (n = {r.comparison_group?.n})</td></tr>
                    <tr><td className="py-1 text-slate-500">Extra gain over comparison (95% interval)</td>
                      <td>{f(r.comparison.did)} ({ci(r.comparison.ci95_did)})</td></tr>
                    <tr><td className="py-1 text-slate-500">Welch p / Cohen's d</td>
                      <td>{f(r.comparison.welch_p, 4)} / {f(r.comparison.cohens_d, 2)}</td></tr>
                  </>
                )}
              </tbody>
            </table>
          </Panel>

          <Panel title="Students">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="text-xs uppercase text-slate-400">
                  <tr><th className="py-1">Roll no</th><th>Name</th><th>Group</th><th>Before</th><th>After</th><th>Change</th></tr>
                </thead>
                <tbody className="divide-y">
                  {r.students.map((s) => (
                    <tr key={s.roll_no ?? s.name}>
                      <td className="py-1">{s.roll_no}</td><td>{s.name}</td>
                      <td>{s.group === 'treatment' ? 'Programme' : 'Comparison'}</td>
                      <td>{f(s.pre)}</td><td>{f(s.post)}</td>
                      <td className={s.change < 0 ? 'text-red-600' : 'text-green-700'}>{s.change > 0 ? '+' : ''}{f(s.change)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>
        </>
      )}
    </div>
  )
}