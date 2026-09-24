import type { ReactNode } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Sparkles } from 'lucide-react'
import { api } from '../lib/api'

interface AiResponse<T> {
  data: T
  cached: boolean
}

interface Props<T> {
  title: string
  hint?: string
  path: string
  body: Record<string, unknown>
  render: (data: T) => ReactNode
}

export default function AiPanel<T>({ title, hint, path, body, render }: Props<T>) {
  const run = useMutation({
    mutationFn: (fresh: boolean) =>
      api<AiResponse<T>>(path, { method: 'POST', body: JSON.stringify({ ...body, fresh }) }),
  })

  return (
    <div className="rounded-xl border border-violet-200 bg-violet-50/50 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="flex items-center gap-2 font-semibold text-violet-900">
            <Sparkles className="h-4 w-4" /> {title}
          </h3>
          {hint && <p className="text-xs text-violet-700/70">{hint}</p>}
        </div>
        <div className="flex items-center gap-3">
          {run.data && (
            <span className="text-xs text-violet-700/70">{run.data.cached ? 'Saved result' : 'Just generated'}</span>
          )}
          {run.data && (
            <button
              onClick={() => run.mutate(true)}
              disabled={run.isPending}
              className="text-sm text-violet-700 hover:underline disabled:opacity-50"
            >
              Regenerate
            </button>
          )}
          {!run.data && (
            <button
              onClick={() => run.mutate(false)}
              disabled={run.isPending}
              className="rounded-lg bg-violet-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-violet-700 disabled:opacity-50"
            >
              {run.isPending ? 'Thinking...' : 'Generate'}
            </button>
          )}
        </div>
      </div>

      {run.isPending && run.data && <p className="mt-3 text-sm text-violet-700">Regenerating...</p>}
      {run.error && <p className="mt-3 text-sm text-red-600">{(run.error as Error).message}</p>}
      {run.data && <div className="mt-3">{render(run.data.data)}</div>}
      <p className="mt-3 text-[11px] text-slate-400">
        AI-written from summary numbers only. Check it before acting. Personal details are never sent.
      </p>
    </div>
  )
}