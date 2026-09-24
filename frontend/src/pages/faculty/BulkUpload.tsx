import { useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../../lib/api'
import { refreshAfterWrite, todayLocal } from '../../lib/refresh'
import type { AssessmentInfo, SheetStudent, UploadResult } from '../../lib/ingestTypes'

const cell = (v: string) => {
  const safe = /^[=+\-@]/.test(v) ? `'${v}` : v // stop spreadsheet formula injection
  return /[",\n]/.test(safe) ? `"${safe.replace(/"/g, '""')}"` : safe
}

function download(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: 'text/csv' }))
  const a = document.createElement('a')
  a.href = url
  a.download = name
  a.click()
  URL.revokeObjectURL(url)
}

export default function BulkUpload({ offeringId }: { offeringId: number }) {
  const qc = useQueryClient()
  const fileInput = useRef<HTMLInputElement>(null)
  const [kind, setKind] = useState<'marks' | 'attendance'>('marks')
  const [aid, setAid] = useState<number | null>(null)
  const [file, setFile] = useState<File | null>(null)
  const [result, setResult] = useState<UploadResult | null>(null)

  const assessments = useQuery({
    queryKey: ['assessments', offeringId],
    queryFn: () => api<AssessmentInfo[]>(`/api/ingest/offerings/${offeringId}/assessments`),
  })
  const currentAid = aid ?? assessments.data?.[assessments.data.length - 1]?.id ?? null

  const run = useMutation({
    mutationFn: (mode: 'preview' | 'commit') => {
      const fd = new FormData()
      fd.append('kind', kind)
      fd.append('mode', mode)
      fd.append('offering_id', String(offeringId))
      if (kind === 'marks' && currentAid) fd.append('assessment_id', String(currentAid))
      fd.append('file', file as File)
      return api<UploadResult>('/api/ingest/upload', { method: 'POST', body: fd })
    },
    onSuccess: (r) => {
      setResult(r)
      if (r.mode === 'commit') {
        refreshAfterWrite(qc)
        setFile(null)
        if (fileInput.current) fileInput.current.value = ''
      }
    },
  })

  const template = async () => {
    const students = await api<SheetStudent[]>(`/api/ingest/offerings/${offeringId}/roster`)
    if (kind === 'marks') {
      download('marks_template.csv',
        ['roll_no,name,score', ...students.map((s) => `${cell(s.roll_no)},${cell(s.full_name)},`)].join('\n'))
    } else {
      const d = todayLocal()
      download('attendance_template.csv',
        ['roll_no,name,date,status', ...students.map((s) => `${cell(s.roll_no)},${cell(s.full_name)},${d},present`)].join('\n'))
    }
  }

  const reset = () => {
    setResult(null)
    run.reset()
  }

  const committed = result?.mode === 'commit'
  const previewed = result?.mode === 'preview'

  return (
    <div className="space-y-4">
      <div className="rounded-xl bg-white p-5 shadow-sm">
        <h3 className="font-semibold text-slate-900">1. What are you uploading?</h3>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          {(['marks', 'attendance'] as const).map((k) => (
            <button
              key={k}
              onClick={() => { setKind(k); reset() }}
              className={`rounded-full px-4 py-1.5 text-sm capitalize ${kind === k ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'}`}
            >
              {k}
            </button>
          ))}
          {kind === 'marks' && (
            <select
              value={currentAid ?? ''}
              onChange={(e) => { setAid(Number(e.target.value)); reset() }}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
            >
              {assessments.data?.map((a) => (
                <option key={a.id} value={a.id}>{a.type} (max {a.max_marks})</option>
              ))}
            </select>
          )}
          <button onClick={() => void template()} className="ml-auto text-sm text-indigo-600 hover:underline">
            Download template (.csv)
          </button>
        </div>
        <p className="mt-3 text-xs text-slate-500">
          {kind === 'marks'
            ? 'Columns: roll_no, score. Re-uploading overwrites existing scores for that assessment.'
            : 'Columns: roll_no, date (2026-09-14 or 14-09-2026), status (present, absent or od). One file can cover many dates.'}
          {' '}Accepts .csv or .xlsx up to 2 MB.
        </p>
      </div>

      <div className="rounded-xl bg-white p-5 shadow-sm">
        <h3 className="font-semibold text-slate-900">2. Choose the file and check it</h3>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <input
            ref={fileInput}
            type="file"
            accept=".csv,.xlsx"
            onChange={(e) => { setFile(e.target.files?.[0] ?? null); reset() }}
            className="text-sm"
          />
          <button
            onClick={() => run.mutate('preview')}
            disabled={!file || run.isPending || (kind === 'marks' && !currentAid)}
            className="rounded-lg bg-slate-800 px-4 py-2 text-sm text-white hover:bg-slate-900 disabled:opacity-50"
          >
            {run.isPending && run.variables === 'preview' ? 'Checking...' : 'Validate file'}
          </button>
        </div>
        {run.error && <p className="mt-3 text-sm text-red-600">{(run.error as Error).message}</p>}
      </div>

      {result && (
        <div className="space-y-4 rounded-xl bg-white p-5 shadow-sm">
          <h3 className="font-semibold text-slate-900">{committed ? 'Import complete' : '3. Preview'}</h3>

          <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
            {[
              ['Rows in file', result.total, 'text-slate-900'],
              ['Valid', result.valid, 'text-green-600'],
              ['New', result.will_create, 'text-slate-900'],
              ['Will overwrite', result.will_update, 'text-amber-600'],
              ['Rows with errors', result.error_count, result.error_count ? 'text-red-600' : 'text-slate-900'],
            ].map(([l, v, c]) => (
              <div key={l as string} className="rounded-lg bg-slate-50 p-3">
                <div className="text-xs uppercase text-slate-400">{l}</div>
                <div className={`text-xl font-bold ${c}`}>{v}</div>
              </div>
            ))}
          </div>

          {committed && (
            <div className="rounded-lg bg-green-50 p-3 text-sm text-green-800">
              Imported {result.imported} rows, skipped {result.skipped}. Dashboards are updated and the alert scan is running in the background.
            </div>
          )}

          {result.errors.length > 0 && (
            <div>
              <h4 className="text-sm font-semibold text-red-700">
                Rows with problems {result.error_count > result.errors.length ? `(showing first ${result.errors.length})` : ''}
              </h4>
              <div className="mt-2 max-h-56 overflow-y-auto rounded-lg border">
                <table className="w-full text-left text-sm">
                  <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                    <tr><th className="px-3 py-2">Row</th><th className="px-3 py-2">Roll no</th><th className="px-3 py-2">Problem</th></tr>
                  </thead>
                  <tbody className="divide-y">
                    {result.errors.map((e, i) => (
                      <tr key={i}>
                        <td className="px-3 py-1.5">{e.row}</td>
                        <td className="px-3 py-1.5 font-mono text-xs">{e.roll_no ?? '—'}</td>
                        <td className="px-3 py-1.5 text-red-700">{e.message}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {result.sample.length > 0 && (
            <div>
              <h4 className="text-sm font-semibold text-slate-700">First valid rows</h4>
              <table className="mt-2 w-full text-left text-sm">
                <thead className="text-xs uppercase text-slate-400">
                  <tr>{Object.keys(result.sample[0]).map((k) => <th key={k} className="px-3 py-1">{k}</th>)}</tr>
                </thead>
                <tbody className="divide-y">
                  {result.sample.map((r, i) => (
                    <tr key={i}>{Object.values(r).map((v, j) => <td key={j} className="px-3 py-1.5">{String(v)}</td>)}</tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {previewed && (
            <div>
              <button
                onClick={() => run.mutate('commit')}
                disabled={result.valid === 0 || run.isPending}
                className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                {run.isPending ? 'Importing...' : `Import ${result.valid} valid rows`}
              </button>
              {result.error_count > 0 && (
                <span className="ml-3 text-sm text-slate-500">
                  The {result.error_count} problem rows will be skipped. Fix them and upload again if needed.
                </span>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  )
}