import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Download, ExternalLink, Sparkles } from 'lucide-react'
import { api } from '../../lib/api'
import { fetchBlob, saveBlob } from '../../lib/download'
import type { ReportDetail, ReportStatus } from '../../lib/reportTypes'
import StatusBadge from '../../components/StatusBadge'
import { useAuth } from '../../store/auth'


function actionsFor(role: string | undefined, status: ReportStatus): { label: string; to: ReportStatus }[] {
  if (status === 'draft') return [{ label: 'Submit for approval', to: 'submitted' }]
  if (status === 'submitted') {
    return role === 'admin'
      ? [{ label: 'Approve', to: 'approved' }, { label: 'Return to draft', to: 'draft' }]
      : [{ label: 'Withdraw to draft', to: 'draft' }]
  }
  return role === 'admin' ? [{ label: 'Reopen', to: 'draft' }] : []
}

function EditorBody({ detail, rid }: { detail: ReportDetail; rid: number }) {
  const qc = useQueryClient()
  const { profile } = useAuth()
  const { report, sections } = detail
  const editable = report.status === 'draft'

  const [drafts, setDrafts] = useState<Record<string, string>>(() =>
    Object.fromEntries(sections.map((s) => [s.key, s.content])),
  )
  const [savedKey, setSavedKey] = useState<string | null>(null)
  const [pdfBusy, setPdfBusy] = useState(false)
  const [pdfErr, setPdfErr] = useState('')

  const html = useQuery({
    queryKey: ['report-html', rid],
    queryFn: async () => (await fetchBlob(`/api/reports/${rid}/html`)).text(),
  })

  const refresh = () => {
    void qc.invalidateQueries({ queryKey: ['report-html', rid] })
    void qc.invalidateQueries({ queryKey: ['report', rid] })
    void qc.invalidateQueries({ queryKey: ['reports'] })
  }

  const save = useMutation({
    mutationFn: (key: string) =>
      api(`/api/reports/${rid}/sections/${key}`, {
        method: 'PUT',
        body: JSON.stringify({ content: drafts[key] ?? '' }),
      }),
    onSuccess: (_d, key) => {
      setSavedKey(key)
      refresh()
    },
  })

  const setStatus = useMutation({
    mutationFn: (to: ReportStatus) =>
      api(`/api/reports/${rid}/status`, { method: 'PATCH', body: JSON.stringify({ status: to }) }),
    onSuccess: refresh,
  })

  const draft = useMutation({
    mutationFn: (key: string) =>
      api<{ data: { text: string }; cached: boolean }>('/api/ai/report-section', {
        method: 'POST',
        body: JSON.stringify({ report_id: rid, key, fresh: true }),
      }),
    onSuccess: (r, key) => setDrafts((d) => ({ ...d, [key]: r.data.text })),
  })

  const addTask = useMutation({
    mutationFn: (key: string) =>
      api('/api/kanban/quick-task', {
        method: 'POST',
        body: JSON.stringify({
          title: `Write "${sections.find((s) => s.key === key)?.title}" – ${report.title}`,
          link: `/reports/${rid}`, source: 'report',
        }),
      }),
  })

  const pdf = async () => {
    setPdfBusy(true)
    setPdfErr('')
    try {
      saveBlob(await fetchBlob(`/api/reports/${rid}/pdf`), `${report.title}.pdf`)
    } catch (e) {
      setPdfErr((e as Error).message)
    } finally {
      setPdfBusy(false)
    }
  }

  const openTab = () => {
    if (html.data) window.open(URL.createObjectURL(new Blob([html.data], { type: 'text/html' })))
  }

  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <Link to="/reports" className="inline-flex items-center gap-1 text-sm text-indigo-600 hover:underline">
        <ArrowLeft className="h-4 w-4" /> Back to reports
      </Link>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-white p-5 shadow-sm">
        <div>
          <h1 className="text-xl font-bold text-slate-900">{report.title}</h1>
          <p className="text-sm text-slate-500">
            {report.department.name} · {report.academic_year} · <StatusBadge status={report.status} />
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={openTab} disabled={!html.data}
            className="flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-2 text-sm hover:bg-slate-50 disabled:opacity-50">
            <ExternalLink className="h-4 w-4" /> Open preview
          </button>
          <button onClick={() => void pdf()} disabled={pdfBusy}
            className="flex items-center gap-1.5 rounded-lg bg-slate-800 px-3 py-2 text-sm text-white hover:bg-slate-900 disabled:opacity-50">
            <Download className="h-4 w-4" /> {pdfBusy ? 'Building PDF...' : 'Download PDF'}
          </button>
          {actionsFor(profile?.role, report.status).map((a) => (
            <button key={a.label} onClick={() => setStatus.mutate(a.to)} disabled={setStatus.isPending}
              className="rounded-lg bg-indigo-600 px-3 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50">
              {a.label}
            </button>
          ))}
        </div>
      </div>
      {pdfErr && <p className="text-sm text-red-600">{pdfErr}</p>}
      {setStatus.error && <p className="text-sm text-red-600">{(setStatus.error as Error).message}</p>}
      {!editable && (
        <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-800">
          This report is {report.status}, so the text is locked. Withdraw or return it to draft to edit.
        </p>
      )}

      <div className="grid gap-4 xl:grid-cols-2">
        <div className="space-y-3">
          {sections.map((s) => (
            <div key={s.key} className="rounded-xl bg-white p-4 shadow-sm">
              <div className="flex items-center justify-between">
                <h3 className="font-semibold text-slate-900">{s.title}</h3>
                <span className="text-xs text-slate-400">
                  {(drafts[s.key] ?? '').trim() ? 'Custom text' : 'Auto text'}
                </span>
              </div>
              <textarea
                rows={4}
                disabled={!editable}
                value={drafts[s.key] ?? ''}
                placeholder={s.default_text}
                onChange={(e) => setDrafts({ ...drafts, [s.key]: e.target.value })}
                className="mt-2 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
              />
              <div className="mt-2 flex items-center gap-3 text-sm">
                <button
                  onClick={() => save.mutate(s.key)}
                  disabled={!editable || save.isPending}
                  className="rounded-lg bg-indigo-600 px-3 py-1.5 text-white hover:bg-indigo-700 disabled:opacity-50"
                >
                  Save
                </button>
                <button
                  disabled={!editable}
                  onClick={() => setDrafts({ ...drafts, [s.key]: s.default_text })}
                  className="text-indigo-600 hover:underline disabled:opacity-50"
                >
                  Start from auto text
                </button>
                <button
                  disabled={!editable || draft.isPending}
                  onClick={() => draft.mutate(s.key)}
                  className="flex items-center gap-1 text-violet-700 hover:underline disabled:opacity-50"
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  {draft.isPending && draft.variables === s.key ? 'Drafting...' : 'Draft with AI'}
                </button>
                <button
                  disabled={!editable}
                  onClick={() => setDrafts({ ...drafts, [s.key]: '' })}
                  className="text-slate-500 hover:underline disabled:opacity-50"
                >
                  Clear (use auto)
                </button>
                <button
                  disabled={addTask.isPending}
                  onClick={() => addTask.mutate(s.key)}
                  className="text-slate-500 hover:underline disabled:opacity-50"
                >
                  + Task
                </button>
                {savedKey === s.key && save.isSuccess && <span className="text-green-600">Saved</span>}
              </div>
            </div>
          ))}
          {save.error && <p className="text-sm text-red-600">{(save.error as Error).message}</p>}
          {draft.error && <p className="text-sm text-red-600">{(draft.error as Error).message}</p>}
        </div>

        <div className="rounded-xl bg-white p-3 shadow-sm">
          <div className="mb-2 px-1 text-sm font-semibold text-slate-900">Live preview</div>
          {html.isLoading && <p className="p-4 text-slate-500">Building preview (first time takes a few seconds)...</p>}
          {html.error && <p className="p-4 text-red-600">{(html.error as Error).message}</p>}
          {html.data && (
            <iframe title="Report preview" srcDoc={html.data} sandbox=""
              className="h-[80vh] w-full rounded-lg border border-slate-200 bg-white" />
          )}
        </div>
      </div>
    </div>
  )
}

export default function ReportEditor() {
  const { reportId } = useParams()
  const rid = Number(reportId)
  const { data, isLoading, error } = useQuery({
    queryKey: ['report', rid],
    queryFn: () => api<ReportDetail>(`/api/reports/${rid}`),
  })
  if (isLoading) return <p className="text-slate-500">Loading report...</p>
  if (error) return <p className="text-red-600">{(error as Error).message}</p>
  if (!data) return null
  return <EditorBody detail={data} rid={rid} />
}