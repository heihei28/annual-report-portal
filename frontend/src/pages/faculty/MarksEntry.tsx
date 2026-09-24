import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../../lib/api'
import { refreshAfterWrite, todayLocal } from '../../lib/refresh'
import type { AssessmentInfo, MarksSheet } from '../../lib/ingestTypes'

function NewAssessment({ offeringId, onCreated }: { offeringId: number; onCreated: (id: number) => void }) {
  const qc = useQueryClient()
  const [f, setF] = useState({ type: '', name: '', max_marks: '50', weightage: '10', held_on: todayLocal() })
  const create = useMutation({
    mutationFn: () =>
      api<AssessmentInfo>(`/api/ingest/offerings/${offeringId}/assessments`, {
        method: 'POST',
        body: JSON.stringify({
          type: f.type.trim(),
          name: f.name.trim() || null,
          max_marks: Number(f.max_marks),
          weightage: Number(f.weightage),
          held_on: f.held_on,
        }),
      }),
    onSuccess: (a) => {
      void qc.invalidateQueries({ queryKey: ['assessments', offeringId] })
      onCreated(a.id)
    },
  })
  const input = 'rounded-lg border border-slate-300 px-3 py-2 text-sm'
  return (
    <div className="rounded-xl border border-dashed border-slate-300 p-4">
      <h3 className="text-sm font-semibold text-slate-900">New assessment</h3>
      <div className="mt-3 grid gap-3 sm:grid-cols-5">
        <input list="types" placeholder="Type (e.g. Quiz1)" value={f.type}
          onChange={(e) => setF({ ...f, type: e.target.value })} className={input} />
        <datalist id="types">
          {['IA1', 'IA2', 'Assignment', 'Model', 'Quiz1', 'Lab'].map((t) => <option key={t} value={t} />)}
        </datalist>
        <input placeholder="Name (optional)" value={f.name}
          onChange={(e) => setF({ ...f, name: e.target.value })} className={input} />
        <input type="number" min="1" placeholder="Max marks" value={f.max_marks}
          onChange={(e) => setF({ ...f, max_marks: e.target.value })} className={input} />
        <input type="number" min="0" max="100" placeholder="Weightage" value={f.weightage}
          onChange={(e) => setF({ ...f, weightage: e.target.value })} className={input} />
        <input type="date" value={f.held_on} onChange={(e) => setF({ ...f, held_on: e.target.value })} className={input} />
      </div>
      <button
        onClick={() => create.mutate()}
        disabled={!f.type.trim() || !Number(f.max_marks) || !f.held_on || create.isPending}
        className="mt-3 rounded-lg bg-slate-800 px-3 py-2 text-sm text-white hover:bg-slate-900 disabled:opacity-50"
      >
        {create.isPending ? 'Creating...' : 'Create assessment'}
      </button>
      {create.error && <p className="mt-2 text-sm text-red-600">{(create.error as Error).message}</p>}
    </div>
  )
}

function MarksGrid({ sheet }: { sheet: MarksSheet }) {
  const qc = useQueryClient()
  const max = sheet.assessment.max_marks
  const [vals, setVals] = useState<Record<string, string>>(() =>
    Object.fromEntries(sheet.students.map((s) => [s.student_id, s.score == null ? '' : String(s.score)])),
  )
  const bad = (v: string) => v !== '' && (isNaN(Number(v)) || Number(v) < 0 || Number(v) > max)
  const anyBad = Object.values(vals).some(bad)
  const filled = Object.values(vals).filter((v) => v !== '').length

  const save = useMutation({
    mutationFn: () =>
      api<{ saved: number }>(`/api/ingest/assessments/${sheet.assessment.id}/marks`, {
        method: 'PUT',
        body: JSON.stringify({
          entries: sheet.students.map((s) => ({
            student_id: s.student_id,
            score: vals[s.student_id] === '' ? null : Number(vals[s.student_id]),
          })),
        }),
      }),
    onSuccess: () => {
      refreshAfterWrite(qc)
      void qc.invalidateQueries({ queryKey: ['marks-sheet'] })
    },
  })

  return (
    <div className="rounded-xl bg-white shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b px-4 py-3">
        <div className="text-sm text-slate-600">
          {sheet.assessment.type} · out of <b>{max}</b> · {filled}/{sheet.students.length} entered
        </div>
        <button
          onClick={() => save.mutate()}
          disabled={anyBad || filled === 0 || save.isPending}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {save.isPending ? 'Saving...' : 'Save marks'}
        </button>
      </div>
      {save.isSuccess && (
        <div className="bg-green-50 px-4 py-2 text-sm text-green-800">
          Saved {save.data.saved} scores. Dashboards are updated and the alert scan is running in the background.
        </div>
      )}
      {save.error && <div className="px-4 py-2 text-sm text-red-600">{(save.error as Error).message}</div>}
      {anyBad && <div className="px-4 py-2 text-sm text-red-600">Fix the red boxes: scores must be between 0 and {max}.</div>}
      <table className="w-full text-left text-sm">
        <thead className="bg-slate-50 text-xs uppercase text-slate-500">
          <tr><th className="px-4 py-2">Roll no</th><th className="px-4 py-2">Name</th><th className="px-4 py-2">Score</th></tr>
        </thead>
        <tbody className="divide-y">
          {sheet.students.map((s) => (
            <tr key={s.student_id}>
              <td className="px-4 py-2 font-mono text-xs">{s.roll_no}</td>
              <td className="px-4 py-2">{s.full_name}</td>
              <td className="px-4 py-2">
                <input
                  type="number" step="0.5" min="0" max={max}
                  value={vals[s.student_id]}
                  onChange={(e) => setVals({ ...vals, [s.student_id]: e.target.value })}
                  className={`w-24 rounded border px-2 py-1 ${bad(vals[s.student_id]) ? 'border-red-500 bg-red-50' : 'border-slate-300'}`}
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function MarksEntry({ offeringId }: { offeringId: number }) {
  const [picked, setPicked] = useState<number | null>(null)
  const list = useQuery({
    queryKey: ['assessments', offeringId],
    queryFn: () => api<AssessmentInfo[]>(`/api/ingest/offerings/${offeringId}/assessments`),
  })
  const current = picked ?? list.data?.[list.data.length - 1]?.id ?? null

  const sheet = useQuery({
    queryKey: ['marks-sheet', current],
    queryFn: () => api<MarksSheet>(`/api/ingest/assessments/${current}/sheet`),
    enabled: current !== null,
  })

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <label className="text-sm text-slate-600">Assessment</label>
        <select
          value={current ?? ''}
          onChange={(e) => setPicked(Number(e.target.value))}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          {list.data?.map((a) => (
            <option key={a.id} value={a.id}>{a.type} (max {a.max_marks})</option>
          ))}
        </select>
      </div>
      {list.error && <p className="text-red-600">{(list.error as Error).message}</p>}
      {sheet.isLoading && <p className="text-slate-500">Loading students...</p>}
      {sheet.error && <p className="text-red-600">{(sheet.error as Error).message}</p>}
      {sheet.data && <MarksGrid key={sheet.data.assessment.id} sheet={sheet.data} />}
      <NewAssessment offeringId={offeringId} onCreated={setPicked} />
    </div>
  )
}