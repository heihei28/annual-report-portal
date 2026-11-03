import { useQuery } from '@tanstack/react-query'
import { api } from '../lib/api'
import type { GapAi, GapAnalysis, GapItem } from '../lib/competencyTypes'
import AiPanel from './AiPanel'
import Panel from './Panel'

const ACTION: Record<GapItem['action'], { label: string; cls: string }> = {
  learn: { label: 'Build this skill', cls: 'bg-indigo-100 text-indigo-700' },
  diagnostic: { label: 'Assess first', cls: 'bg-amber-100 text-amber-700' },
  blocked: { label: 'After prerequisites', cls: 'bg-slate-200 text-slate-600' },
}

function Card({ it, rank, p }: { it: GapItem; rank?: number; p: GapAnalysis['params'] }) {
  return (
    <div className="rounded-lg border border-slate-200 p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          {rank && (
            <span className="grid h-6 w-6 place-items-center rounded-full bg-slate-900 text-xs font-bold text-white">
              {rank}
            </span>
          )}
          <span className="font-medium text-slate-900">{it.name}</span>
          <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${ACTION[it.action].cls}`}>
            {ACTION[it.action].label}
          </span>
          {!it.in_role && (
            <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-500">supporting prerequisite</span>
          )}
        </div>
        <span className="text-sm text-slate-600">Priority {it.score}</span>
      </div>
      <div className="mt-2 h-1.5 rounded bg-slate-100">
        <div className="h-1.5 rounded bg-indigo-600" style={{ width: `${it.score}%` }} />
      </div>

      <p className="mt-2 text-sm text-slate-700">{it.why}</p>

      <div className="mt-2 flex flex-wrap gap-2 text-xs text-slate-600">
        <span className="rounded bg-slate-100 px-2 py-0.5">{it.current}% → {it.required}%</span>
        <span className="rounded bg-slate-100 px-2 py-0.5">about {it.effort_hours} h of effort</span>
        {it.readiness_gain > 0 && (
          <span className="rounded bg-green-100 px-2 py-0.5 text-green-700">+{it.readiness_gain} readiness points</span>
        )}
        {it.unlocks.length > 0 && (
          <span className="rounded bg-sky-100 px-2 py-0.5 text-sky-700">Unlocks: {it.unlocks.join(', ')}</span>
        )}
      </div>

      <details className="mt-2 text-sm">
        <summary className="cursor-pointer text-indigo-600">How this was scored</summary>
        <div className="mt-2 space-y-2 rounded-lg bg-slate-50 p-3 text-xs text-slate-600">
          <p>
            Direct value = importance ({it.importance}) x gap ({it.gap} points) = <b>{it.direct_value}</b>. Downstream
            value (what this skill unlocks) = <b>{it.downstream_value}</b>. Estimated effort = <b>{it.effort_hours} h</b>.
          </p>
          <p className="text-slate-400">
            priority = (direct + {p.beta} x downstream) / effort^{p.alpha}, scaled so the top item is 100.
          </p>
          {it.evidence.length > 0 ? (
            <div>
              <div className="font-semibold text-slate-700">Evidence behind the current level ({it.confidence}% confidence)</div>
              <ul className="mt-1 list-disc space-y-0.5 pl-4">
                {it.evidence.map((e, i) => (
                  <li key={i}>{e.label} · {e.source} · {e.score}%{e.date ? ` · ${e.date}` : ''}</li>
                ))}
              </ul>
            </div>
          ) : (
            <p>No evidence has been recorded for this skill yet.</p>
          )}
        </div>
      </details>
    </div>
  )
}

interface Props {
  studentId?: string
  roleCode: string
}

export default function GapPanel({ studentId, roleCode }: Props) {
  const { data, isLoading, error } = useQuery({
    queryKey: ['skills', 'gaps', studentId ?? 'me', roleCode],
    queryFn: () => {
      const q = new URLSearchParams({ role_code: roleCode })
      if (studentId) q.set('student_id', studentId)
      return api<GapAnalysis>(`/api/competency/gaps?${q.toString()}`)
    },
  })

  if (isLoading) return <p className="text-slate-500">Analysing skill gaps...</p>
  if (error) return <p className="text-red-600">{(error as Error).message}</p>
  if (!data) return null

  const lookup = new Map([...data.ready, ...data.blocked].map((x) => [x.code, x.name]))

  return (
    <Panel
      title={`What to work on first for ${data.role.name}`}
      hint="Ranked by role importance, gap size, what each skill unlocks and estimated effort"
    >
      <div className="mb-4 flex flex-wrap items-center gap-4 rounded-lg bg-indigo-50 p-3 text-sm">
        <div>
          <div className="text-xs uppercase text-slate-400">Readiness now</div>
          <div className="text-xl font-bold text-slate-900">{data.readiness}%</div>
        </div>
        <div className="text-slate-400">→</div>
        <div>
          <div className="text-xs uppercase text-slate-400">If the top 3 are closed</div>
          <div className="text-xl font-bold text-green-700">{data.projected_readiness}%</div>
        </div>
        <p className="text-xs text-slate-500">
          Direct gain only: {data.projected_from.join(', ') || 'nothing to close'}. Skills that unlock others add more once
          their prerequisites are met.
        </p>
      </div>

      {data.ready.length === 0 && data.blocked.length === 0 && (
        <p className="text-sm text-slate-500">
          No actionable gaps. Every skill with enough evidence meets this role's requirement.
        </p>
      )}

      {data.ready.length > 0 && (
        <div className="space-y-3">
          <h4 className="text-sm font-semibold text-slate-800">Start here</h4>
          {data.ready.map((it, i) => <Card key={it.code} it={it} rank={i + 1} p={data.params} />)}
        </div>
      )}

      {data.blocked.length > 0 && (
        <div className="mt-5 space-y-3">
          <h4 className="text-sm font-semibold text-slate-800">Waiting on prerequisites</h4>
          {data.blocked.map((it) => <Card key={it.code} it={it} p={data.params} />)}
        </div>
      )}

      {data.ready.length > 0 && (
        <div className="mt-5">
          <AiPanel<GapAi>
            key={`${roleCode}-${studentId ?? 'me'}`}
            title="Plain-language explanation"
            hint="Gemini rephrases the top 5 recommendations and suggests a first step. It cannot change the ranking."
            path="/api/competency/gaps/explain"
            body={{ student_id: studentId ?? null, role_code: roleCode }}
            render={(d) => (
              <div className="space-y-3">
                <p className="text-sm text-slate-800">{d.summary}</p>
                {d.items.map((x) => (
                  <div key={x.code} className="rounded-lg bg-white p-3 text-sm ring-1 ring-violet-100">
                    <div className="font-medium text-slate-900">{lookup.get(x.code) ?? x.code}</div>
                    <p className="mt-1 text-slate-700">{x.why}</p>
                    <p className="mt-1 text-slate-600"><b>This week:</b> {x.first_step}</p>
                  </div>
                ))}
              </div>
            )}
          />
        </div>
      )}
    </Panel>
  )
}