import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../../lib/api'
import { refreshAfterWrite, todayLocal } from '../../lib/refresh'
import type { AttendanceSheet } from '../../lib/ingestTypes'

type Status = 'present' | 'absent' | 'od'
const OPTIONS: { key: Status; label: string; on: string }[] = [
  { key: 'present', label: 'Present', on: 'bg-green-600 text-white' },
  { key: 'absent', label: 'Absent', on: 'bg-red-600 text-white' },
  { key: 'od', label: 'OD', on: 'bg-sky-600 text-white' },
]

function AttendanceGrid({ offeringId, sheet }: { offeringId: number; sheet: AttendanceSheet }) {
  const qc = useQueryClient()
  const [vals, setVals] = useState<Record<string, Status>>(() =>
    Object.fromEntries(sheet.students.map((s) => [s.student_id, s.status ?? 'present'])),
  )
  const alreadySaved = sheet.students.some((s) => s.status)
  const absent = Object.values(vals).filter((v) => v === 'absent').length

  const save = useMutation({
    mutationFn: () =>
      api<{ saved: number }>(`/api/ingest/offerings/${offeringId}/attendance`, {
        method: 'PUT',
        body: JSON.stringify({
          date: sheet.date,
          entries: sheet.students.map((s) => ({ student_id: s.student_id, status: vals[s.student_id] })),
        }),
      }),
    onSuccess: () => {
      refreshAfterWrite(qc)
      void qc.invalidateQueries({ queryKey: ['att-sheet'] })
    },
  })

  const setAll = (s: Status) =>
    setVals(Object.fromEntries(sheet.students.map((x) => [x.student_id, s])))

  return (
    <div className="rounded-xl bg-white shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b px-4 py-3">
        <div className="text-sm text-slate-600">
          {alreadySaved ? 'Attendance already recorded for this date (saving will overwrite it). ' : ''}
          {absent} absent of {sheet.students.length}
        </div>
        <div className="flex gap-2">
          <button onClick={() => setAll('present')} className="rounded-lg border border-slate-300 px-3 py-2 text-sm hover:bg-slate-50">
            All present
          </button>
          <button
            onClick={() => save.mutate()}
            disabled={save.isPending}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {save.isPending ? 'Saving...' : 'Save attendance'}
          </button>
        </div>
      </div>
      {save.isSuccess && (
        <div className="bg-green-50 px-4 py-2 text-sm text-green-800">
          Saved {save.data.saved} records. Dashboards are updated and the alert scan is running in the background.
        </div>
      )}
      {save.error && <div className="px-4 py-2 text-sm text-red-600">{(save.error as Error).message}</div>}
      <table className="w-full text-left text-sm">
        <thead className="bg-slate-50 text-xs uppercase text-slate-500">
          <tr><th className="px-4 py-2">Roll no</th><th className="px-4 py-2">Name</th><th className="px-4 py-2">Status</th></tr>
        </thead>
        <tbody className="divide-y">
          {sheet.students.map((s) => (
            <tr key={s.student_id}>
              <td className="px-4 py-2 font-mono text-xs">{s.roll_no}</td>
              <td className="px-4 py-2">{s.full_name}</td>
              <td className="px-4 py-2">
                <div className="flex gap-1">
                  {OPTIONS.map((o) => (
                    <button
                      key={o.key}
                      onClick={() => setVals({ ...vals, [s.student_id]: o.key })}
                      className={`rounded px-3 py-1 text-xs ${vals[s.student_id] === o.key ? o.on : 'bg-slate-100 text-slate-600 hover:bg-slate-200'}`}
                    >
                      {o.label}
                    </button>
                  ))}
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function AttendanceEntry({ offeringId }: { offeringId: number }) {
  const [day, setDay] = useState(todayLocal())
  const sheet = useQuery({
    queryKey: ['att-sheet', offeringId, day],
    queryFn: () => api<AttendanceSheet>(`/api/ingest/offerings/${offeringId}/attendance-sheet?date=${day}`),
    enabled: !!day,
  })

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <label className="text-sm text-slate-600">Date</label>
        <input
          type="date" value={day} max={todayLocal()}
          onChange={(e) => setDay(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        />
      </div>
      {sheet.isLoading && <p className="text-slate-500">Loading students...</p>}
      {sheet.error && <p className="text-red-600">{(sheet.error as Error).message}</p>}
      {sheet.data && <AttendanceGrid key={`${offeringId}-${day}`} offeringId={offeringId} sheet={sheet.data} />}
    </div>
  )
}